import io
import os
import time
import uuid
import zipfile

import requests

LANG = os.environ.get("LANG_CODE", "pt")
MANGADEX_API = "https://api.mangadex.org"
HEADERS = {"User-Agent": "BookdropCLI/1.0"}
ALLOW_NSFW = os.environ.get("ALLOW_NSFW", "false").strip().lower() in ("1", "true", "yes", "sim")

TAGS_BLOQUEADAS_NSFW = {
    "ecchi",
    "erotica",
    "gore",
    "hentai",
    "sexual violence",
    "smut",
    "incest",
}

def buscar_livros(topico, tentativas=3):
    r = None
    for i in range(tentativas):
        try:
            r = requests.get(
                "https://gutendex.com/books/",
                params={"languages": LANG, "topic": topico},
                timeout=30,
            )
            r.raise_for_status()
            break
        except requests.RequestException as e:
            if i == tentativas - 1:
                raise
            print(f"Falha ({e}). Tentando de novo em 10 segundos...")
            time.sleep(10)

    return [b for b in r.json()["results"] if "application/epub+zip" in b["formats"]]


def buscar_mangas(titulo="", tag_ids=None, limite=50):
    params = {
        "limit": limite,
        "availableTranslatedLanguage[]": ["pt-br", "pt"],
        "includes[]": ["author"],
    }

    if not ALLOW_NSFW:
        params["contentRating[]"] = ["safe", "suggestive"]

    if titulo:
        params["title"] = titulo
        params["order[relevance]"] = "desc"
    else:
        params["order[latestUploadedChapter]"] = "desc"

    if tag_ids:
        params["includedTags[]"] = tag_ids

    r = requests.get(f"{MANGADEX_API}/manga", params=params, headers=HEADERS, timeout=30)
    r.raise_for_status()

    resultados = []
    for item in r.json()["data"]:
        attrs = item["attributes"]

        # Dupla garantia: ignora caso a API retorne algo fora de safe/suggestive
        if not ALLOW_NSFW and attrs.get("contentRating") not in ("safe", "suggestive"):
            continue

        titulos = attrs["title"]
        nome = (
            titulos.get("pt-br")
            or titulos.get("pt")
            or titulos.get("en")
            or next(iter(titulos.values()))
        )

        if not any(k in titulos for k in ("pt-br", "pt", "en")):
            for alt in attrs.get("altTitles", []):
                if "pt-br" in alt or "pt" in alt or "en" in alt:
                    nome = alt.get("pt-br") or alt.get("pt") or alt.get("en")
                    break

        autores = [
            {"name": rel["attributes"]["name"]}
            for rel in item.get("relationships", [])
            if rel["type"] == "author" and "attributes" in rel
        ]

        resultados.append({
            "id": item["id"],
            "title": nome,
            "authors": autores,
            "tipo": "manga",
        })
    return resultados

def buscar_capitulos_manga(manga_id):
    r = requests.get(
        f"{MANGADEX_API}/manga/{manga_id}/feed",
        params={
            "translatedLanguage[]": ["pt-br", "pt"],
            "order[chapter]": "asc",
            "limit": 100,
        },
        headers=HEADERS,
        timeout=30,
    )
    r.raise_for_status()

    capitulos = []
    for item in r.json()["data"]:
        attrs = item["attributes"]
        if attrs.get("pages", 0) == 0:
            continue
        num = attrs.get("chapter") or "S/N"
        titulo_cap = attrs.get("title") or ""
        label = f"Cap. {num}" + (f" - {titulo_cap}" if titulo_cap else "")
        capitulos.append({
            "id": item["id"],
            "title": label,
            "chapter": num,
        })
    return capitulos


def baixar_capitulo_como_epub(manga_titulo, capitulo):
    r = requests.get(
        f"{MANGADEX_API}/at-home/server/{capitulo['id']}",
        headers=HEADERS,
        timeout=30,
    )
    r.raise_for_status()
    dados = r.json()

    base_url = dados["baseUrl"]
    chapter_hash = dados["chapter"]["hash"]
    arquivos = dados["chapter"]["data"]  # <-- qualidade original

    imagens = []
    for i, arquivo in enumerate(arquivos, 1):
        img_url = f"{base_url}/data/{chapter_hash}/{arquivo}"  # <-- /data/
        resp = requests.get(img_url, headers=HEADERS, timeout=30)
        resp.raise_for_status()
        ext = arquivo.split(".")[-1].lower()
        media_type = "image/png" if ext == "png" else "image/jpeg"
        imagens.append((f"img_{i:03d}.{ext}", media_type, resp.content))

    titulo_completo = f"{manga_titulo} - {capitulo['title']}"
    return _empacotar_imagens_epub(titulo_completo, imagens)

def _empacotar_imagens_epub(titulo, imagens):
    buf = io.BytesIO()
    book_id = str(uuid.uuid4())

    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)

        zf.writestr(
            "META-INF/container.xml",
            """<?xml version="1.0" encoding="UTF-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles>
    <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>
  </rootfiles>
</container>""",
        )

        manifest_items = []
        spine_items = []

        for idx, (nome_img, media_type, conteudo_img) in enumerate(imagens, 1):
            zf.writestr(f"OEBPS/images/{nome_img}", conteudo_img)
            manifest_items.append(f'<item id="img{idx}" href="images/{nome_img}" media-type="{media_type}"/>')

            pagina_nome = f"page_{idx:03d}.xhtml"
            xhtml = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
<head>
  <meta name="viewport" content="width=1072, height=1448"/>
  <title>Página {idx}</title>
  <style>
    @page {{ margin: 0; padding: 0; }}
    html, body {{
      margin: 0;
      padding: 0;
      width: 1072px;
      height: 1448px;
      background-color: #000000;
    }}
    svg {{
      width: 100%;
      height: 100%;
      display: block;
    }}
  </style>
</head>
<body>
  <svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" version="1.1" width="100%" height="100%" viewBox="0 0 1072 1448" preserveAspectRatio="xMidYMid meet">
    <image width="1072" height="1448" xlink:href="images/{nome_img}"/>
  </svg>
</body>
</html>"""
            zf.writestr(f"OEBPS/{pagina_nome}", xhtml)
            manifest_items.append(
                f'<item id="p{idx}" href="{pagina_nome}" media-type="application/xhtml+xml" properties="svg"/>'
            )
            spine_items.append(f'<itemref idref="p{idx}"/>')

        content_opf = f"""<?xml version="1.0" encoding="UTF-8"?>
<package xmlns="http://www.idpf.org/2007/opf" unique-identifier="BookId" version="3.0" prefix="rendition: http://www.idpf.org/vocab/rendition/#">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
    <dc:title>{titulo}</dc:title>
    <dc:language>pt</dc:language>
    <dc:identifier id="BookId">{book_id}</dc:identifier>
    <meta property="dcterms:modified">2026-12-09T12:00:00Z</meta>
    <meta property="rendition:layout">pre-paginated</meta>
    <meta property="rendition:orientation">portrait</meta>
    <meta property="rendition:spread">none</meta>
    <meta name="fixed-layout" content="true"/>
    <meta name="book-type" content="comic"/>
    <meta name="original-resolution" content="1072x1448"/>
  </metadata>
  <manifest>
    {''.join(manifest_items)}
  </manifest>
  <spine page-progression-direction="rtl">
    {''.join(spine_items)}
  </spine>
</package>"""
        zf.writestr("OEBPS/content.opf", content_opf)

    return buf.getvalue()
def buscar_tags_manga():
    r = requests.get(f"{MANGADEX_API}/manga/tag", headers=HEADERS, timeout=30)
    r.raise_for_status()

    tags = []
    for item in r.json()["data"]:
        attrs = item["attributes"]
        grupo = attrs.get("group")

        # Se ALLOW_NSFW for False, ignora o grupo "content" (Gore, Sexual Violence, etc.)
        if not ALLOW_NSFW and grupo == "content":
            continue

        if grupo not in ("genre", "theme", "content"):
            continue

        nomes = attrs["name"]
        nome_en = (nomes.get("en") or "").strip().lower()
        if not ALLOW_NSFW and nome_en in TAGS_BLOQUEADAS_NSFW:
            continue

        nome = nomes.get("pt-br") or nomes.get("pt") or nomes.get("en")
        tags.append({
            "id": item["id"],
            "title": nome,
            "grupo": grupo,
        })

    return sorted(tags, key=lambda t: t["title"])
def buscar_mangas(titulo="", tag_ids=None, limite=50):
    params = {
        "limit": limite,
        "availableTranslatedLanguage[]": ["pt-br", "pt"],
        "includes[]": ["author"],
    }

    if titulo:
        params["title"] = titulo
        params["order[relevance]"] = "desc"
    else:
        params["order[latestUploadedChapter]"] = "desc"

    if tag_ids:
        params["includedTags[]"] = tag_ids

    r = requests.get(f"{MANGADEX_API}/manga", params=params, headers=HEADERS, timeout=30)
    r.raise_for_status()

    resultados = []
    for item in r.json()["data"]:
        attrs = item["attributes"]
        titulos = attrs["title"]
        nome = (
            titulos.get("pt-br")
            or titulos.get("pt")
            or titulos.get("en")
            or next(iter(titulos.values()))
        )

        # Se o título principal vier em romaji/coreano e houver título em inglês/PT nos alternativos
        if not any(k in titulos for k in ("pt-br", "pt", "en")):
            for alt in attrs.get("altTitles", []):
                if "pt-br" in alt or "pt" in alt or "en" in alt:
                    nome = alt.get("pt-br") or alt.get("pt") or alt.get("en")
                    break

        autores = [
            {"name": rel["attributes"]["name"]}
            for rel in item.get("relationships", [])
            if rel["type"] == "author" and "attributes" in rel
        ]

        resultados.append({
            "id": item["id"],
            "title": nome,
            "authors": autores,
            "tipo": "manga",
        })
    return resultados