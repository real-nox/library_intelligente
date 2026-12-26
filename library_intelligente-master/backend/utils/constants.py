ORDINALS = {"premier": 1, "1er": 1, "deuxieme": 2, "second": 2, "troisieme": 3,
            "quatrieme": 4, "cinquieme": 5, "dernier": -1}

NUM = r"(\d+(?:[.,]\d+)?)"

MATIERE_INDEX = {
    "math": "mathématiques", "ar": "arabe", "fr": "français", "svt": "sciences",
    "ei": "éducation islamique", "eng": "anglais", "info": "informatique", "ss": "sciences sociales",
    "cahiers": "cahiers", "stylos": "stylos", "geo": "géométrie", "papier": "papier",
    "protege": "protège-cahiers", "des": "dessin et loisirs", "crayons": "crayons",
    "fournitures": "fournitures",
}

MATIERE_AFFICHEE = {
    "math": "Mathématiques", "ar": "Arabe", "fr": "Français", "svt": "Sciences (SVT)",
    "ei": "Éducation islamique", "eng": "Anglais", "info": "Informatique", "ss": "Sciences sociales",
    "cahiers": "Cahiers", "stylos": "Stylos", "geo": "Géométrie", "papier": "Papier",
    "protege": "Protège-cahiers", "des": "Dessin et loisirs", "crayons": "Crayons",
    "fournitures": "Fournitures",
}

_EXTRA_NAMES = {"maths": "math", "mathematique": "math", "sciences svt": "svt", "sciences": "svt",
                "sciences de la vie et de la terre": "svt", "protege cahiers": "protege",
                "protege cahier": "protege", "dessin": "des"}