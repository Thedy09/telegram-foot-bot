#!/usr/bin/env python3
"""
Test rapide : envoie UN post tout de suite pour vérifier que tout marche.

Usage :
  python test_post.py                # post texte (catégorie au hasard)
  python test_post.py info_cdm       # post texte d'une catégorie précise
  python test_post.py poster         # envoie un poster (image + légende)
"""
import sys
from bot import send, POSTS

if __name__ == "__main__":
    category = sys.argv[1] if len(sys.argv) > 1 else next(iter(POSTS))
    print(f"Envoi d'un post de la catégorie : {category}")
    send(category)
    print("Terminé. Va vérifier sur ton canal Telegram.")
