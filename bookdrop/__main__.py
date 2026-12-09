import random

from dotenv import load_dotenv
load_dotenv()
from .envio import enviar
from .fontes import (
    baixar_capitulo_como_epub,
    buscar_capitulos_manga,
    buscar_livros,
    buscar_mangas,
    buscar_tags_manga,
)

CATEGORIAS = {
    "1": ("Ficção", "fiction"),
    "2": ("Poesia", "poetry"),
    "3": ("Drama e teatro", "drama"),
    "4": ("História", "history"),
    "5": ("Filosofia", "philosophy"),
    "6": ("Biografia", "biography"),
    "7": ("Infantil", "children"),
    "8": ("Mangá", "manga"),
}


def menu():
    print("Escolha uma categoria:")
    for numero, (nome, _) in CATEGORIAS.items():
        print(f"  {numero}) {nome}")

    while True:
        opcao = input("Opção: ").strip()
        if opcao in CATEGORIAS:
            return CATEGORIAS[opcao]
        print("Opção inválida, tente de novo.")


def mostrar_estante(nome, livros):
    largura = 78
    print("=" * largura)
    print(f"  ESTANTE: {nome}")
    print("=" * largura)
    for i, livro in enumerate(livros, 1):
        titulo = livro["title"][:45]
        autores = ", ".join(a["name"] for a in livro.get("authors", [])) or "autor desconhecido"
        print(f"  {i:>2}. {titulo:<45} | {autores[:25]}")
    print("=" * largura)
    print("   0. Escolher um aleatório")
    print("=" * largura)


def escolher(itens, prompt="Número do livro: "):
    while True:
        opcao = input(prompt).strip()
        if opcao == "0":
            return random.choice(itens)
        if opcao.isdigit() and 1 <= int(opcao) <= len(itens):
            return itens[int(opcao) - 1]
        print("Número inválido, tente de novo.")

def escolher_categoria_manga():
    print("Carregando categorias do MangaDex...")
    tags = buscar_tags_manga()

    largura = 78
    print("=" * largura)
    print("  CATEGORIAS DE MANGÁ")
    print("=" * largura)
    # Exibe em 2 colunas para caber limpo no terminal
    metade = (len(tags) + 1) // 2
    for i in range(metade):
        esq = f"  {i + 1:>2}. {tags[i]['title']:<30}"
        dir_ = ""
        if i + metade < len(tags):
            idx_dir = i + metade
            dir_ = f" | {idx_dir + 1:>2}. {tags[idx_dir]['title']}"
        print(esq + dir_)
    print("=" * largura)
    print("   0. Escolher uma categoria aleatória")
    print("=" * largura)

    return escolher(tags, "Número da categoria: ")


def fluxo_manga():
    print("\nComo deseja buscar?")
    print("  1) Filtrar por categoria / gênero (Top 50)")
    print("  2) Buscar por nome (ou recentes em PT-BR)")

    modo = input("Opção: ").strip()
    tag_ids = None
    termo = ""
    titulo_estante = "Mangás (Top 50)"

    if modo == "1":
        tag = escolher_categoria_manga()
        tag_ids = [tag["id"]]
        titulo_estante = f"Mangás - {tag['title']} (50)"
    else:
        termo = input("Buscar mangá (Enter para 50 recentes em PT-BR): ").strip()
        if termo:
            titulo_estante = f"Busca: {termo}"

    print("Buscando no MangaDex...")
    mangas = buscar_mangas(titulo=termo, tag_ids=tag_ids, limite=50)
    if not mangas:
        raise SystemExit("Nenhum mangá encontrado em português com esse filtro.")

    mostrar_estante(titulo_estante, mangas)
    manga = escolher(mangas, "Número do mangá: ")

    print(f"Buscando capítulos de {manga['title']}...")
    capitulos = buscar_capitulos_manga(manga["id"])
    if not capitulos:
        raise SystemExit("Nenhum capítulo disponível em português para este mangá.")

    mostrar_estante(f"Capítulos - {manga['title']}", capitulos)
    cap = escolher(capitulos, "Número do capítulo: ")

    print(f"Baixando páginas e montando EPUB de {cap['title']}...")
    epub_bytes = baixar_capitulo_como_epub(manga["title"], cap)
    enviar({"title": f"{manga['title']} - {cap['title']}"}, conteudo_pronto=epub_bytes)

def main():
    nome, topico = menu()
    if topico == "manga":
        fluxo_manga()
        return

    print(f"Buscando livros de {nome}...")
    livros = buscar_livros(topico)
    if not livros:
        raise SystemExit("Nenhum livro com EPUB encontrado nesta categoria.")

    mostrar_estante(nome, livros)
    enviar(escolher(livros))


if __name__ == "__main__":
    main()