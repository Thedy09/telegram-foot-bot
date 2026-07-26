from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import Settings
from app.models.db import ContentPost, WeeklyRun
from app.services.content_generator import (
    generate_week,
    telegram_caption,
    week_key_for,
)
from app.services.telegram_publisher import TelegramPublisher


def _save_markdown(post_body: str, slug: str, week_key: str) -> Path:
    out_dir = Path("content/weekly") / week_key
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{slug}.md"
    path.write_text(post_body, encoding="utf-8")
    return path


def run_weekly_campaign(
    db: Session,
    settings: Settings,
    *,
    week_key: str | None = None,
    publish_telegram: bool = True,
    force: bool = False,
) -> dict:
    week_key = week_key or week_key_for()
    existing = db.query(WeeklyRun).filter(WeeklyRun.week_key == week_key).first()
    if existing and existing.status == "done" and not force:
        return {
            "week_key": week_key,
            "status": "already_done",
            "posts_generated": existing.posts_generated,
            "posts_published": existing.posts_published,
            "log": existing.log,
        }

    posts = generate_week(settings, week_key=week_key)
    publisher = TelegramPublisher(settings)
    logs: list[str] = []
    published = 0
    created = 0

    for post in posts:
        row = db.query(ContentPost).filter(ContentPost.slug == post.slug).first()
        if not row:
            row = ContentPost(
                week_key=post.week_key,
                title=post.title,
                slug=post.slug,
                body_md=post.body_md,
                partner=post.partner,
                channel=post.channel,
                status="draft",
            )
            db.add(row)
            db.flush()
            created += 1
            _save_markdown(post.body_md, post.slug, week_key)
            logs.append(f"+ créé: {post.slug}")
        else:
            logs.append(f"= existant: {post.slug}")

        if publish_telegram and row.status != "published":
            caption = telegram_caption(post, settings)
            result = publisher.publish(caption)
            if result.skipped:
                row.status = "ready"
                logs.append(f"~ telegram skip: {result.error}")
            elif result.ok:
                row.status = "published"
                row.telegram_message_id = result.message_id
                row.published_at = datetime.now(timezone.utc)
                published += 1
                logs.append(f"✓ publié telegram: {post.slug} #{result.message_id}")
            else:
                row.status = "error"
                logs.append(f"✗ telegram erreur: {result.error}")

    if not existing:
        existing = WeeklyRun(week_key=week_key)
        db.add(existing)

    existing.posts_generated = created if created else len(posts)
    existing.posts_published = published
    existing.status = "done"
    existing.log = "\n".join(logs)
    db.commit()

    return {
        "week_key": week_key,
        "status": "done",
        "posts_generated": existing.posts_generated,
        "posts_published": existing.posts_published,
        "telegram_configured": publisher.configured,
        "log": existing.log,
    }
