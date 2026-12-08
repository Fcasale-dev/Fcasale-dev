#!/usr/bin/env python3
"""
Gera dark_mode.svg e light_mode.svg: uma mesa vista de cima em ASCII
(teclado, caneca, bloco de anotações, celular e mouse) ao lado de um painel
de informações no estilo neofetch. Só usa a biblioteca padrão do Python.

Uso:
    python3 gerar_readme.py            # usa a API pública do GitHub para as estatísticas
    GITHUB_TOKEN=xxx python3 gerar_readme.py   # (opcional) evita limite de requisições

Edite o dicionário PERFIL abaixo para mudar os textos.
"""
import datetime as dt
import hashlib
import json
import os
import re
import urllib.request
from html import escape

USUARIO = "Fcasale-dev"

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
DESENHO_FONTE, DESENHO_LINHA = 9, 10.8   # px (fonte e altura de linha do desenho)

TEMAS = {
    "dark_mode.svg": dict(bg="#161b22", text="#c9d1d9", key="#ffa657",
                          value="#a5d6ff", dots="#616e7f", add="#3fb950",
                          borda="#8b949e"),
    "light_mode.svg": dict(bg="#f6f8fa", text="#24292f", key="#953800",
                           value="#0a3069", dots="#c2cfde", add="#1a7f37",
                           borda="#57606a"),
}

# ---- Desenho: mesa vista de cima (teclado, caneca, bloco, celular, mouse) ----
# Classes de cor: borda (contornos), value (legendas), key (destaque),
# add (verde) e dots (detalhes apagados).

UNIDADE = 6   # largura, em caracteres, de uma tecla 1u

# Layout ANSI 60% + linha de F: (legenda, largura em unidades). 15u por linha.
TECLADO = [
    [("Esc", 1)] + [(f"F{i}", 1) for i in range(1, 13)] + [("Del", 2)],
    [(c, 1) for c in "`1234567890-="] + [("<--", 2)],
    [("Tab", 1.5)] + [(c, 1) for c in "QWERTYUIOP[]"] + [("\\", 1.5)],
    [("Caps", 1.75)] + [(c, 1) for c in "ASDFGHJKL;'"] + [("Enter", 2.25)],
    [("Shift", 2.25)] + [(c, 1) for c in "ZXCVBNM,./"] + [("Shift", 2.75)],
    [("Ctrl", 1.25), ("Win", 1.25), ("Alt", 1.25), ("", 6.25),
     ("Alt", 1.25), ("Fn", 1.25), ("Menu", 1.25), ("Ctrl", 1.25)],
]
DESTAQUE = {"Esc", "Enter", "F", "C"}   # legendas coloridas (F e C = suas iniciais)

BLOCO = [
    " o   o   o   o   o   o   o ",
    ".-------------------------.",
    "|  TODO                   |",
    "|  ~~~~                   |",
    "|  [x] spring boot api    |",
    "|  [x] 2fa (totp)         |",
    "|  [x] docker + ci        |",
    "|  [x] trivy scan         |",
    "|  [ ] deploy no gcp      |",
    "|  [ ] mais cafe          |",
    "|                         |",
    "'-------------------------'",
]

CANECA = [
    r"      (   (       ",
    r"       )   )      ",
    r"      (   (       ",
    r"    .-'''''-.     ",
    r"   /  .---.  \__  ",
    r"  |  ( ~~~ )  |  )",
    r"  |   '---'   |_/ ",
    r"   \         /    ",
    r"    '-.___.-'     ",
]

CELULAR = [
    ".-----------.",
    "|  .-----.  |",
    "| | 09:41 | |",
    "| |       | |",
    "| | $ git | |",
    "| |  push | |",
    "| |   OK  | |",
    "| '-------' |",
    "|    ( )    |",
    "'-----------'",
]

MOUSE = [
    r"   .----|----.   ",
    r"  /     |     \  ",
    r" |      |      | ",
    r" |     [ ]     | ",
    r" |      |      | ",
    r" |------'------| ",
    r" |             | ",
    r" |             | ",
    r"  \           /  ",
    r"   '---------'   ",
]


class Tela:
    """Grade de caracteres; cada posição guarda (caractere, classe de cor)."""

    def __init__(self, largura, altura):
        self.w, self.h = largura, altura
        self.g = [[(" ", None) for _ in range(largura)] for _ in range(altura)]

    def put(self, x, y, ch, cls):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.g[y][x] = (ch, cls)

    def texto(self, x, y, s, cls):
        for i, ch in enumerate(s):
            if ch != " ":
                self.put(x + i, y, ch, cls)

    def bloco(self, x, y, linhas, cls, cor=None):
        """Desenha várias linhas; 'cor(ch, linha, i)' pode trocar a classe de um caractere."""
        for j, l in enumerate(linhas):
            for i, ch in enumerate(l):
                if ch != " ":
                    self.put(x + i, y + j, ch, (cor(ch, l, i) if cor else None) or cls)

    def linhas(self):
        out = []
        for linha in self.g:
            while linha and linha[-1][0] == " ":
                linha = linha[:-1]
            out.append(linha)
        while out and not out[-1]:
            out.pop()
        return out


def desenhar_teclado(t, x0, y0):
    """Desenha o teclado com a carcaça em volta; devolve a altura usada."""
    larg = 15 * UNIDADE
    alt = len(TECLADO) * 3 + 3          # 3 linhas por tecla + folga + bordas
    t.texto(x0, y0, "." + "-" * (larg + 1) + ".", "borda")
    for j in range(1, alt - 1):
        t.put(x0, y0 + j, "|", "borda")
        t.put(x0 + larg + 2, y0 + j, "|", "borda")
    t.texto(x0, y0 + alt - 1, "'" + "-" * (larg + 1) + "'", "borda")

    for r, fila in enumerate(TECLADO):
        y = y0 + 1 + r * 3 + (1 if r > 0 else 0)   # espaço extra abaixo da linha de F
        u = 0.0
        for legenda, tam in fila:
            ini = x0 + 2 + round(u * UNIDADE)
            w = round((u + tam) * UNIDADE) - round(u * UNIDADE) - 1   # 1 coluna de folga
            t.texto(ini, y, "." + "-" * (w - 2) + ".", "borda")
            t.put(ini, y + 1, "|", "borda")
            t.put(ini + w - 1, y + 1, "|", "borda")
            t.texto(ini, y + 2, "'" + "-" * (w - 2) + "'", "borda")
            if legenda:
                cls = "key" if legenda in DESTAQUE else "value"
                lx = ini + 1 + max(0, (w - 2 - len(legenda)) // 2)
                t.texto(lx, y + 1, legenda[: w - 2], cls)
            u += tam
    return alt


def desenho():
    largura = 15 * UNIDADE + 3
    t = Tela(largura, 60)

    # topo: bloco de anotações (esq.), caneca (dir.) e o cabo do teclado no meio
    def cor_bloco(ch, l, i):
        if "[x]" in l and l.index("[x]") <= i < l.index("[x]") + 3:
            return "add"
        if l.startswith("|") and 0 < i < len(l) - 1:
            return "key" if ch == "~" or "TODO" in l else "value"
        return None

    t.bloco(2, 0, BLOCO, "borda", cor_bloco)
    t.bloco(largura - 22, 2, CANECA, "borda",
            lambda ch, l, i: "dots" if l.strip()[0] in "()" else "key" if ch == "~" else None)

    y_tec = 14
    cx = 15 * UNIDADE // 2 + 2
    cabo = [(0, "|"), (0, "|"), (1, "\\"), (2, "|"), (2, "|"), (2, "|"), (1, "/"),
            (0, "|"), (-1, "/"), (-2, "|"), (-2, "|"), (-1, "\\"), (0, "|"), (0, "|")]
    for j, (dx, ch) in enumerate(cabo):
        t.put(cx + dx, j, ch, "dots")

    alt = desenhar_teclado(t, 0, y_tec)

    # baixo: celular (esq.) e mouse (dir.)
    y_baixo = y_tec + alt + 2
    t.bloco(8, y_baixo, CELULAR, "borda",
            lambda ch, l, i: "add" if "OK" in l and ch in "OK" else
                             "value" if l.startswith("| |") and 3 < i < len(l) - 4 else None)
    t.bloco(largura - 28, y_baixo, MOUSE, "borda",
            lambda ch, l, i: "key" if ch in "[]" else None)
    return t.linhas()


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


def contribuicoes_ultimo_ano():
    """Contribuições dos últimos 12 meses (o número do gráfico verde do perfil).
    Só existe na API GraphQL, que exige token: na Action o GITHUB_TOKEN já vem pronto;
    para rodar no seu PC use: GITHUB_TOKEN=$(gh auth token) python3 gerar_readme.py
    Commits em repositórios privados só entram se 'Private contributions' estiver
    ativado em Contribution settings, no seu perfil."""
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        return "-"
    consulta = ('{ user(login: "%s") { contributionsCollection '
                '{ contributionCalendar { totalContributions } } } }' % USUARIO)
    req = urllib.request.Request(
        "https://api.github.com/graphql", data=json.dumps({"query": consulta}).encode(),
        headers={"Authorization": f"Bearer {token}", "User-Agent": "readme-generator"})
    with urllib.request.urlopen(req, timeout=15) as r:
        dados = json.load(r)
    return dados["data"]["user"]["contributionsCollection"]["contributionCalendar"]["totalContributions"]


def api(url):
    req = urllib.request.Request(url, headers={"User-Agent": "readme-generator"})
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r)


def estatisticas():
    """Tudo aqui é buscado na API do GitHub a cada execução: nada para editar à mão."""
    vazio = {"Repos": "-", "Commits": "-", "Followers": "-", "Contrib": "-", "Top": "-"}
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
        try:
            contrib = contribuicoes_ultimo_ano()
        except Exception:
            contrib = "-"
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
            "Contrib": contrib,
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
            linhas.append(linha_dupla(("Followers", stats["Followers"]), ("Contributions (1y)", stats["Contrib"])))
            linhas.append(linha_item("Top Languages", stats["Top"]))
    return linhas


def svg(tema, desenho_linhas, linhas):
    c = TEMAS[tema]
    altura_linha = 20
    topo = 30
    x_ascii = 15
    cols = max(len(l) for l in desenho_linhas)
    x_painel = x_ascii + int(cols * DESENHO_FONTE * 0.61) + 30
    largura = x_painel + int(LARGURA_PAINEL * 9.8) + 25
    altura = max(topo + len(linhas) * altura_linha, 20 + len(desenho_linhas) * DESENHO_LINHA) + 15

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" font-family="ConsolasFallback,Consolas,'
        f'\'Courier New\',monospace" width="{largura}px" height="{altura}px" font-size="16px">',
        "<style>",
        "@font-face{src:local('Consolas'),local('Consolas Bold');font-family:'ConsolasFallback';"
        "font-display:swap;-webkit-size-adjust:109%;size-adjust:109%;}",
        f".key{{fill:{c['key']};}} .value{{fill:{c['value']};}} .dots{{fill:{c['dots']};}}",
        f".text{{fill:{c['text']};}} .add{{fill:{c['add']};}} .borda{{fill:{c['borda']};}}",
        "text,tspan{white-space:pre;}",
        "</style>",
        f'<rect width="{largura}px" height="{altura}px" fill="{c["bg"]}" rx="15"/>',
        f'<text x="{x_ascii}" y="{topo}" font-size="{DESENHO_FONTE}px">',
    ]
    for i, l in enumerate(desenho_linhas):
        # agrupa caracteres vizinhos da mesma cor num único <tspan>
        partes, atual, cls = [], "", None
        for ch, k in l:
            if ch == " ":
                k = cls  # espaço não muda a cor
            if k != cls and atual:
                partes.append((cls, atual))
                atual = ""
            atual += ch
            cls = k
        if atual:
            partes.append((cls, atual))
        spans = "".join(f'<tspan class="{k or "borda"}">{escape(t)}</tspan>' for k, t in partes)
        out.append(f'<tspan x="{x_ascii}" y="{22 + i * DESENHO_LINHA}">{spans}</tspan>')
    out.append("</text>")

    out.append(f'<text x="{x_painel}" y="{topo}" class="text">')
    for i, partes in enumerate(linhas):
        spans = "".join(f'<tspan class="{cls}">{escape(t)}</tspan>' for cls, t in partes)
        out.append(f'<tspan x="{x_painel}" y="{topo + i * altura_linha}">{spans}</tspan>')
    out.append("</text>")
    out.append("</svg>")
    return "\n".join(out)


def atualizar_readme(base, conteudo):
    """Coloca '?v=<hash do cartão>' nos links das imagens do README.md.
    Quando um número muda, o link muda junto e o navegador/GitHub baixa a
    imagem nova em vez de mostrar a versão antiga guardada em cache."""
    caminho = os.path.join(base, "README.md")
    if not os.path.exists(caminho):
        return
    versao = hashlib.sha1(conteudo.encode()).hexdigest()[:10]
    with open(caminho, encoding="utf-8") as f:
        readme = f.read()
    novo = re.sub(r'((?:src|srcset)="(?:dark|light)_mode\.svg)(\?v=[0-9a-f]*)?"', rf'\1?v={versao}"', readme)
    if novo != readme:
        with open(caminho, "w", encoding="utf-8") as f:
            f.write(novo)
        print("README.md atualizado: v =", versao)


def main():
    base = os.path.dirname(os.path.abspath(__file__))
    linhas = construir_linhas(estatisticas())
    desenho_linhas = desenho()
    gerados = ""
    for tema in TEMAS:
        conteudo = svg(tema, desenho_linhas, linhas)
        gerados += conteudo
        with open(os.path.join(base, tema), "w", encoding="utf-8") as f:
            f.write(conteudo)
        print("gerado:", tema)
    atualizar_readme(base, gerados)


if __name__ == "__main__":
    main()
