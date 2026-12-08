#!/usr/bin/env python3
"""
Gera dark_mode.svg e light_mode.svg: retrato ASCII (a partir de foto.png)
ao lado de um painel de informações no estilo neofetch.

Uso:
    python3 gerar_readme.py            # usa a API pública do GitHub para as estatísticas
    GITHUB_TOKEN=xxx python3 gerar_readme.py   # (opcional) evita limite de requisições

Edite o dicionário PERFIL abaixo para mudar os textos.
"""
import datetime as dt
import json
import os
import urllib.request
from html import escape

from PIL import Image, ImageEnhance, ImageOps, ImageDraw, ImageFilter

USUARIO = "Fcasale-dev"
FOTO = "foto.png"

# ---- Configuração do painel -------------------------------------------------
# Data de início usada no "Uptime" (troque pela sua data de nascimento).
NASCIMENTO = dt.date(2002, 5, 7)

PERFIL = [
    ("titulo", f"felipe@{USUARIO.lower()}"),
    ("item", "OS", "Linux, Windows 11, Android"),
    ("item", "Uptime", "__UPTIME__"),
    ("item", "Host", "Backend Developer"),
    ("item", "Kernel", "Java 21 · Spring Boot 4"),
    ("item", "IDE", "VS Code, Eclipse, Android Studio"),
    ("vazio",),
    ("item", "Languages.Programming", "Java, JavaScript, Python, SQL, Bash"),
    ("item", "Languages.Web", "HTML, CSS, PWA"),
    ("item", "Languages.Mobile", "React Native"),
    ("item", "Languages.Real", "Português, English"),
    ("vazio",),
    ("item", "Database", "MySQL, IndexedDB"),
    ("item", "Security", "JWT, 2FA (TOTP), BCrypt, AES-GCM"),
    ("item", "Testing", "JUnit, node:test, Puppeteer"),
    ("item", "DevOps", "Docker, GitHub Actions, GitLab CI, Trivy"),
    ("item", "Cloud", "Google Cloud, Tailscale, systemd"),
    ("item", "Tools", "Git, Maven, Figma"),
    ("vazio",),
    ("secao", "Contact"),
    ("item", "Email", "felipecasale75@gmail.com"),
    ("vazio",),
    ("secao", "GitHub Stats"),
    ("stats",),
]

LARGURA_PAINEL = 62          # caracteres por linha do painel
ASCII_COLS, ASCII_ROWS = 100, 72
ASCII_FONTE, ASCII_LINHA = 7, 7.5   # px

TEMAS = {
    "dark_mode.svg": dict(bg="#161b22", text="#c9d1d9", key="#ffa657",
                          value="#a5d6ff", dots="#616e7f", add="#3fb950",
                          sub="#f85149", ascii="#c9d1d9"),
    "light_mode.svg": dict(bg="#f6f8fa", text="#24292f", key="#953800",
                           value="#0a3069", dots="#c2cfde", add="#1a7f37",
                           sub="#cf222e", ascii="#24292f"),
}

# ---- Retrato ASCII ----------------------------------------------------------
RAMPA = " .:-=+*#%@"
GAMA_ESCURO, GAMA_CLARO = 1.4, 0.45
NIVEIS = 14   # níveis de opacidade dos caracteres (mais tons além da rampa)
OPAC_MIN = 0.12   # opacidade do caractere mais fraco
FORCA_LUZ = 0.75   # 0 = sem correção de luz, 1 = correção total


def mascara_pessoa(im):
    """Separa a pessoa do fundo: remove verde (árvores) e branco (parede) e
    limita a um formato de cabeça + ombros."""
    w, h = im.size
    cor = Image.new("L", (w, h))
    px, mp = im.load(), cor.load()
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y]
            mx, mn = max(r, g, b), min(r, g, b)
            fundo = (g > r + 3 and g > b) or (mx > 170 and mx - mn < 40)
            mp[x, y] = 0 if fundo else 255
    cor = cor.filter(ImageFilter.MedianFilter(7))

    forma = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(forma)
    d.ellipse((w * 0.12, h * 0.00, w * 0.89, h * 0.80), fill=255)    # cabeça
    d.rectangle((w * 0.24, h * 0.55, w * 0.80, h * 0.85), fill=255)  # pescoço
    d.ellipse((w * -0.25, h * 0.74, w * 1.25, h * 1.80), fill=255)   # ombros
    return Image.composite(cor, forma.point(lambda _: 0), forma)


def equalizar_luz(cinza, mascara, forca=0.6):
    """Compensa luz desigual (um lado do rosto mais escuro) dividindo a imagem
    pela sua versão muito borrada; 'forca' mistura com o original."""
    w, h = cinza.size
    preenchida = Image.composite(cinza, Image.new("L", (w, h), 128), mascara)
    luz = preenchida.filter(ImageFilter.GaussianBlur(w * 0.10))
    out = Image.new("L", (w, h))
    pc, pl, po = cinza.load(), luz.load(), out.load()
    for y in range(h):
        for x in range(w):
            norm = min(255, pc[x, y] * 128 / max(pl[x, y], 1))
            po[x, y] = int(pc[x, y] * (1 - forca) + norm * forca)
    return out


def retrato_ascii(caminho, cols=ASCII_COLS, rows=ASCII_ROWS, inverter=False):
    rgb = Image.open(caminho).convert("RGB")
    mascara = mascara_pessoa(rgb)
    # Contraste calibrado só no rosto, para destacar olhos, sobrancelhas e boca.
    w, h = rgb.size
    rosto = Image.new("L", (w, h), 0)
    ImageDraw.Draw(rosto).ellipse((w * 0.22, h * 0.25, w * 0.80, h * 0.75), fill=255)
    cinza = equalizar_luz(rgb.convert("L"), mascara, forca=FORCA_LUZ)
    cinza = ImageOps.autocontrast(cinza, cutoff=(1, 2), mask=rosto)
    cinza = cinza.filter(ImageFilter.UnsharpMask(radius=4, percent=160, threshold=1))

    cinza = cinza.resize((cols, rows), Image.LANCZOS)
    mascara = mascara.resize((cols, rows), Image.LANCZOS)
    pc, pm = cinza.load(), mascara.load()
    n = len(RAMPA) - 1
    linhas = []
    for y in range(rows):
        linha = []
        for x in range(cols):
            if pm[x, y] < 128:
                linha.append((" ", 0))
                continue
            v = pc[x, y] / 255
            # curva de contraste: separa olhos/sobrancelhas/boca do tom da pele
            if inverter:          # tema claro: escuro = caractere denso
                v = (1 - v) ** GAMA_CLARO
            else:
                v = v ** GAMA_ESCURO
            char = RAMPA[1 + round((0.05 + 0.95 * v) * (n - 1))]
            nivel = 1 + round(v * (NIVEIS - 1))   # intensidade da cor
            linha.append((char, nivel))
        while linha and linha[-1][0] == " ":
            linha.pop()
        linhas.append(linha)
    return linhas


# ---- Dados dinâmicos --------------------------------------------------------
def uptime(inicio):
    hoje = dt.date.today()
    anos = hoje.year - inicio.year
    meses = hoje.month - inicio.month
    dias = hoje.day - inicio.day
    if dias < 0:
        meses -= 1
        ultimo = (hoje.replace(day=1) - dt.timedelta(days=1)).day
        dias += ultimo
    if meses < 0:
        anos -= 1
        meses += 12
    s = lambda n, a, b: f"{n} {a if n == 1 else b}"
    return f"{s(anos, 'year', 'years')}, {s(meses, 'month', 'months')}, {s(dias, 'day', 'days')}"


def api(url):
    req = urllib.request.Request(url, headers={"User-Agent": "readme-generator"})
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r)


def estatisticas():
    """Tudo aqui é buscado na API do GitHub a cada execução: nada para editar à mão."""
    vazio = {"Repos": "-", "Commits": "-", "Followers": "-", "Since": "-", "Top": "-"}
    try:
        user = api(f"https://api.github.com/users/{USUARIO}")
        repos, pagina = [], 1
        while True:
            lote = api(f"https://api.github.com/users/{USUARIO}/repos?per_page=100&page={pagina}")
            repos += lote
            if len(lote) < 100:
                break
            pagina += 1
        try:
            commits = api(f"https://api.github.com/search/commits?q=author:{USUARIO}&per_page=1")["total_count"]
        except Exception:
            commits = "-"
        # linguagens mais usadas = linguagem principal dos seus repositórios (sem forks)
        contagem = {}
        for r in repos:
            if r.get("language") and not r.get("fork"):
                contagem[r["language"]] = contagem.get(r["language"], 0) + 1
        top = sorted(contagem, key=lambda k: -contagem[k])[:3]
        return {
            "Repos": user.get("public_repos", 0),
            "Commits": commits,
            "Followers": user.get("followers", 0),
            "Since": user.get("created_at", "-")[:4],
            "Top": ", ".join(top) or "-",
        }
    except Exception as e:  # sem internet / limite da API
        print("Aviso: não foi possível buscar estatísticas:", e)
        return vazio


# ---- Montagem do SVG --------------------------------------------------------
def linha_item(chave, valor):
    """'. Chave: ...... valor' ocupando LARGURA_PAINEL colunas."""
    pontos = LARGURA_PAINEL - len(chave) - len(str(valor)) - 5
    pontos = max(pontos, 1)
    return [("dots", ". "), ("key", chave), ("text", ":"),
            ("dots", " " + "." * pontos + " "), ("value", str(valor))]


def linha_dupla(a, b):
    """Duas estatísticas na mesma linha, separadas por |."""
    meia = (LARGURA_PAINEL - 3) // 2
    out = []
    for i, (k, v) in enumerate((a, b)):
        if i:
            meia = LARGURA_PAINEL - 3 - meia
        pontos = max(meia - len(k) - len(str(v)) - 4, 1)
        if i:
            out.append(("text", " | "))
        else:
            out.append(("dots", ". "))
        out += [("key", k), ("text", ":"), ("dots", " " + "." * pontos + " "), ("value", str(v))]
    return out


def construir_linhas(stats):
    linhas = []
    for item in PERFIL:
        tipo = item[0]
        if tipo == "titulo":
            nome = item[1]
            linhas.append([("text", nome + " "),
                           ("dots", "-" * (LARGURA_PAINEL - len(nome) - 1))])
        elif tipo == "secao":
            t = f"- {item[1]} "
            linhas.append([("text", t), ("dots", "-" * (LARGURA_PAINEL - len(t)))])
        elif tipo == "vazio":
            linhas.append([("dots", ". ")])
        elif tipo == "item":
            valor = uptime(NASCIMENTO) if item[2] == "__UPTIME__" else item[2]
            linhas.append(linha_item(item[1], valor))
        elif tipo == "stats":
            linhas.append(linha_dupla(("Repos", stats["Repos"]), ("Commits", stats["Commits"])))
            linhas.append(linha_dupla(("Followers", stats["Followers"]), ("On GitHub since", stats["Since"])))
            linhas.append(linha_item("Top Languages", stats["Top"]))
    return linhas


def svg(tema, ascii_linhas, linhas):
    c = TEMAS[tema]
    altura_linha = 20
    topo = 30
    x_ascii = 15
    x_painel = x_ascii + int(ASCII_COLS * ASCII_FONTE * 0.61) + 30
    largura = x_painel + int(LARGURA_PAINEL * 9.8) + 25
    altura = max(topo + len(linhas) * altura_linha, 20 + len(ascii_linhas) * ASCII_LINHA) + 15

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" font-family="ConsolasFallback,Consolas,'
        f'\'Courier New\',monospace" width="{largura}px" height="{altura}px" font-size="16px">',
        "<style>",
        "@font-face{src:local('Consolas'),local('Consolas Bold');font-family:'ConsolasFallback';"
        "font-display:swap;-webkit-size-adjust:109%;size-adjust:109%;}",
        f".key{{fill:{c['key']};}} .value{{fill:{c['value']};}} .dots{{fill:{c['dots']};}}",
        f".text{{fill:{c['text']};}} .ascii{{fill:{c['ascii']};}}",
        " ".join(f".a{k}{{fill-opacity:{OPAC_MIN + (1 - OPAC_MIN) * (k - 1) / (NIVEIS - 1):.2f};}}"
                 for k in range(1, NIVEIS + 1)),
        "text,tspan{white-space:pre;}",
        "</style>",
        f'<rect width="{largura}px" height="{altura}px" fill="{c["bg"]}" rx="15"/>',
        f'<text x="{x_ascii}" y="{topo}" class="ascii" font-size="{ASCII_FONTE}px">',
    ]
    for i, l in enumerate(ascii_linhas):
        # agrupa caracteres vizinhos com a mesma intensidade num único <tspan>
        partes, atual, nivel = [], "", None
        for ch, nv in l:
            if ch == " ":
                nv = nivel  # espaço não muda a cor
            if nv != nivel and atual:
                partes.append((nivel, atual))
                atual = ""
            atual += ch
            nivel = nv
        if atual:
            partes.append((nivel, atual))
        spans = "".join(f'<tspan class="a{nv or 1}">{escape(t)}</tspan>' for nv, t in partes)
        out.append(f'<tspan x="{x_ascii}" y="{22 + i * ASCII_LINHA}">{spans}</tspan>')
    out.append("</text>")

    out.append(f'<text x="{x_painel}" y="{topo}" class="text">')
    for i, partes in enumerate(linhas):
        spans = "".join(f'<tspan class="{cls}">{escape(t)}</tspan>' for cls, t in partes)
        out.append(f'<tspan x="{x_painel}" y="{topo + i * altura_linha}">{spans}</tspan>')
    out.append("</text>")
    out.append("</svg>")
    return "\n".join(out)


def main():
    base = os.path.dirname(os.path.abspath(__file__))
    linhas = construir_linhas(estatisticas())
    for tema in TEMAS:
        ascii_linhas = retrato_ascii(os.path.join(base, FOTO), inverter=tema.startswith("light"))
        with open(os.path.join(base, tema), "w", encoding="utf-8") as f:
            f.write(svg(tema, ascii_linhas, linhas))
        print("gerado:", tema)


if __name__ == "__main__":
    main()
