import os
import smtplib
from email.message import EmailMessage

from dotenv import load_dotenv
import requests
load_dotenv()
KINDLE_EMAIL = os.environ.get("KINDLE_EMAIL")
SMTP_USER = os.environ.get("SMTP_USER")
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD")


def enviar(livro, conteudo_pronto=None):
    if conteudo_pronto is not None:
        conteudo = conteudo_pronto
    else:
        url = livro["formats"]["application/epub+zip"]
        conteudo = requests.get(url, timeout=60).content

    nome = "".join(c for c in livro["title"] if c.isalnum() or c in " -_")[:60] + ".epub"

    msg = EmailMessage()
    msg["From"] = SMTP_USER
    msg["To"] = KINDLE_EMAIL
    msg["Subject"] = livro["title"]
    msg.set_content("Enviado pelo Bookdrop.")
    msg.add_attachment(conteudo, maintype="application", subtype="epub+zip", filename=nome)

    with smtplib.SMTP("smtp.gmail.com", 587) as s:
        s.starttls()
        s.login(SMTP_USER, SMTP_PASSWORD)
        s.send_message(msg)

    print("Enviado:", livro["title"])