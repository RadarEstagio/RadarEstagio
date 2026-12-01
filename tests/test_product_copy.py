import html as marcacao_html
import re
from html.parser import HTMLParser
from pathlib import Path

from radar.pipeline import DIAS_ATE_APAGAR_CADASTRO_PENDENTE, DIAS_ATE_APAGAR_CONTA_NAO_CONFIRMADA
from radar.settings import Settings

RAIZ = Path(__file__).parent.parent


def test_landing_exibe_promessa_multiarea_limite_canal_e_condicao_do_piloto():
    html = (RAIZ / "web/index.html").read_text()
    css = (RAIZ / "web/assets/styles.css").read_text()

    assert '<span class="hero-title-primary">Cansado de procurar estágio?</span>' in html
    assert '<span class="hero-title-secondary">Nós levamos ele até&nbsp;você.</span>' in html
    assert ".hero-title-primary { color: var(--ink); }" in css
    assert ".hero-title-primary { display: block; }" in css
    assert (
        ".hero-title-secondary { padding-bottom: .1em; color: var(--accent-emphasis); "
        "font-weight: 700; "
        "background: var(--pincelada) no-repeat 0 100% / 100% .42em; "
        "-webkit-box-decoration-break: slice; box-decoration-break: slice; }"
    ) in css
    assert css.count('--pincelada: url("data:image/svg+xml,') == 2
    assert ".continuacao { color: var(--accent-emphasis); }" in css
    assert "diferentes áreas" in html
    assert "até sete recomendações explicadas no Telegram" in html
    assert "Busca automática todo dia" in html
    assert "100% automático" not in html
    assert "Vagas que atendem seu perfil" in html
    assert "Pare de procurar estágio" not in html
    assert "A IA compara" not in html


def test_landing_atualiza_metadados_sociais_para_a_promessa_real():
    html = (RAIZ / "web/index.html").read_text()

    assert '<meta name="twitter:card" content="summary_large_image" />' in html
    assert html.count("até sete recomendações explicadas no Telegram") >= 3
    assert "As vagas certas chegam até você" not in html


def test_demo_da_landing_e_identificada_e_repete_o_formato_da_entrega():
    html = (RAIZ / "web/index.html").read_text()
    css = (RAIZ / "web/assets/styles.css").read_text()

    assert "exemplo ilustrativo" in html.lower()
    assert "não é uma vaga real" in html.lower()
    assert "Nota 83/100" in html
    assert "Requisitos atendidos:" in html
    assert "Requisitos a conferir no seu perfil:" in html
    assert ">match<" not in html.lower()
    assert (
        ".chat-message-kicker span { color: var(--muted); font-size: 8px; font-weight: 500;" in css
    )


def test_demo_do_chat_respeita_preferencia_de_movimento_reduzido():
    css = (RAIZ / "web/assets/styles.css").read_text()

    regra_reduzida = css[css.index("@media (prefers-reduced-motion: reduce)") :]
    assert "animation-delay: 0ms !important" in regra_reduzida
    assert ".chat-typing { display: none; }" in regra_reduzida


def test_demo_do_chat_aguarda_rolagem_enquanto_exibe_digitacao():
    html = (RAIZ / "web/index.html").read_text()
    css = (RAIZ / "web/assets/styles.css").read_text()
    javascript = (RAIZ / "web/assets/app.js").read_text()

    assert 'class="hero-demo is-waiting"' in html
    assert ".hero-demo.is-waiting .chat-typing { opacity: 1; }" in css
    assert "const ROLAGEM_MINIMA_ATE_CHAT = 90;" in javascript
    assert "if (!heroLadoALado && window.scrollY < ROLAGEM_MINIMA_ATE_CHAT) return;" in javascript


def test_hero_poe_o_titulo_a_esquerda_e_o_chat_a_direita_na_tela_larga():
    css = (RAIZ / "web/assets/styles.css").read_text()
    javascript = (RAIZ / "web/assets/app.js").read_text()
    tela_larga = css[css.index("@media (min-width: 981px) {") :]
    tela_larga = tela_larga[: tela_larga.index("\n}\n")]

    assert "grid-template-columns: minmax(0, 1.08fr) minmax(0, 1fr)" in tela_larga
    assert "text-align: left;" in tela_larga
    assert ".hero-demo { justify-self: end;" in tela_larga
    assert 'window.matchMedia?.("(min-width: 981px)")' in javascript


def test_landing_termos_e_privacidade_comecam_no_tema_claro_ou_no_escolhido():
    script = (
        '<script>document.documentElement.dataset.tema = "claro"; '
        'try { if (localStorage.getItem("radar-tema") === "escuro") '
        'document.documentElement.dataset.tema = "escuro"; } catch {}</script>'
    )

    for pagina in ("web/index.html", "web/termos.html", "web/privacidade.html"):
        html = (RAIZ / pagina).read_text()
        assert script in html, pagina
        assert "prefers-color-scheme" not in html, pagina


def test_hero_da_landing_nao_tem_halo_verde_ao_fundo():
    css = (RAIZ / "web/assets/styles.css").read_text()

    assert ".hero > .hero-grid { background: none; animation: none; }" in css


def test_chat_do_hero_nao_tem_ondas_animadas_ao_fundo():
    html = (RAIZ / "web/index.html").read_text()
    css = (RAIZ / "web/assets/styles.css").read_text()

    assert "orbit" not in html
    assert "orbit" not in css
    assert "@keyframes ondular" not in css


def test_marca_leva_ao_topo_pelo_hero_e_nao_pelo_cabecalho_grudado():
    html = (RAIZ / "web/index.html").read_text()
    css = (RAIZ / "web/assets/styles.css").read_text()

    assert "position: sticky; top: 0;" in css[css.index(".site-header {") :]
    assert '<header class="site-header">' in html
    assert '<main id="conteudo">\n      <section class="hero" id="inicio">' in html
    assert html.count('id="inicio"') == 1
    assert html.count('href="#inicio"') == 2
    assert "#conteudo > section[id] { scroll-margin-top: 100px; }" in css


def test_faq_cobre_fontes_telegram_ausencia_candidatura_e_conta():
    html = (RAIZ / "web/index.html").read_text()

    for trecho in (
        "não cobre todo o mercado",
        "até sete recomendações",
        "Dias sem vaga podem acontecer",
        "a candidatura fica com você",
        "Preciso vincular o Telegram?",
        "Posso pausar ou apagar minha conta?",
    ):
        assert trecho in html


def test_landing_nao_promete_chegada_antecipada_ou_edicao_inexistente():
    html = (RAIZ / "web/index.html").read_text()

    assert "Chegue antes" not in html
    assert "você poderá editar depois" not in html
    assert "Direto no Telegram" in html


def test_cartao_com_o_radar_responde_a_duvida_de_se_candidatar():
    html = (RAIZ / "web/index.html").read_text()
    inicio = html.index('class="comparison-card comparison-radar"')
    cartao = html[inicio:].split("</article>", 1)[0]

    assert "Aviso do que conferir antes de se candidatar" in cartao
    assert "Curso, período e cidade já conferidos" not in cartao


def test_faq_conta_o_que_fica_de_fora_no_lugar_da_secao_da_peneira():
    html = (RAIZ / "web/index.html").read_text()
    faq = html[html.index('<section class="faq section"') :].split("</section>", 1)[0]

    assert "Vaga de outra área, que pede anos de experiência ou que fica longe de você" in faq
    assert "a mesma vaga não chega duas vezes" in faq
    assert "“requisitos a conferir no seu perfil”" in faq


def test_landing_e_cadastro_dizem_para_que_servem_os_dados():
    html = (RAIZ / "web/index.html").read_text()

    assert "selecionar e entregar vagas, manter sua conta e medir o uso" in html
    assert "Supabase, Telegram e GitHub Actions" in html
    assert "Seu perfil serve para selecionar vagas" in html
    assert "Nada é vendido nem compartilhado" not in html


def test_aviso_de_privacidade_aponta_para_o_painel_que_passou_a_existir():
    html = (RAIZ / "web/index.html").read_text()

    assert "fale com a equipe do projeto" not in html
    assert "entre na sua conta pelo botão de cadastro" in html
    assert 'id="delete-account"' in html


def test_aviso_de_privacidade_do_cadastro_aparece_tambem_no_celular():
    css = (RAIZ / "web/assets/styles.css").read_text()

    assert ".privacy-note { display: none; }" not in css


def test_campos_na_tela_de_toque_tem_16px_para_o_iphone_nao_ampliar_ao_tocar():
    css = (RAIZ / "web/assets/styles.css").read_text()
    toque = "@media (pointer: coarse)"
    html = (RAIZ / "web/index.html").read_text()

    for seletor in (".field input", ".field select"):
        assert declaracoes_do_css(css, seletor, media=toque)["font-size"] == "16px"
    campos = _campos_de_digitar(html)
    assert len(campos) >= 8
    assert [nome for nome, dentro_de_field in campos if not dentro_de_field] == []


class _LeitorDeCampos(HTMLParser):
    VAZIOS = {"input", "img", "br", "meta", "link", "hr", "source", "path", "circle"}

    def __init__(self):
        super().__init__()
        self.abertos: list[bool] = []
        self.campos: list[tuple[str, bool]] = []

    def handle_starttag(self, tag, attrs):
        atributos = dict(attrs)
        e_field = "field" in (atributos.get("class") or "").split()
        de_digitar = atributos.get("type") not in ("checkbox", "radio")
        if tag in ("input", "select", "textarea") and de_digitar:
            nome = atributos.get("id") or atributos.get("name") or tag
            self.campos.append((nome, any(self.abertos) or e_field))
        if tag not in self.VAZIOS:
            self.abertos.append(e_field)

    def handle_endtag(self, tag):
        if tag not in self.VAZIOS and self.abertos:
            self.abertos.pop()


def _campos_de_digitar(html: str) -> list[tuple[str, bool]]:
    leitor = _LeitorDeCampos()
    leitor.feed(html)
    return leitor.campos


def test_cadastro_no_celular_abre_no_formulario_e_leva_a_apresentacao_para_baixo():
    css = (RAIZ / "web/assets/styles.css").read_text()
    celular = "@media (max-width: 760px)"
    apresentacao = declaracoes_do_css(css, ".dialog-intro", media=celular)
    titulo = declaracoes_do_css(css, ".dialog-intro h2", media=celular)

    assert declaracoes_do_css(css, ".dialog-shell", media=celular)["flex-direction"] == "column"
    assert apresentacao["order"] == "1"
    assert apresentacao["background"] == "none"
    assert titulo["clip-path"] == "inset(50%)"
    assert "display" not in titulo
    marca = declaracoes_do_css(css, ".dialog-intro .radar-mark-dialog", media=celular)
    assert marca["display"] == "none"
    assert "display" not in declaracoes_do_css(css, ".privacy-note", media=celular)


def test_cadastro_rola_no_celular_em_vez_de_cortar_o_botao():
    css = (RAIZ / "web/assets/styles.css").read_text()
    regra_do_celular = css[css.index("@media (max-width: 760px)") :]

    assert "overflow-y: auto" in regra_do_celular.split(".dialog-shell")[0]


def declaracoes_do_css(css: str, seletor: str, media: str | None = None) -> dict[str, str]:
    declaracoes: dict[str, str] = {}
    blocos_abertos: list[str] = []
    posicao = 0
    while (fechamento := css.find("}", posicao)) != -1:
        abertura = css.find("{", posicao)
        if abertura == -1 or fechamento < abertura:
            blocos_abertos.pop()
            posicao = fechamento + 1
            continue
        cabecalho = " ".join(css[posicao:abertura].split())
        if cabecalho.startswith("@"):
            blocos_abertos.append(cabecalho)
            posicao = abertura + 1
            continue
        fim = css.index("}", abertura)
        contexto = blocos_abertos[-1] if blocos_abertos else None
        if contexto == media and seletor in [parte.strip() for parte in cabecalho.split(",")]:
            for declaracao in css[abertura + 1 : fim].split(";"):
                if ":" in declaracao:
                    propriedade, valor = declaracao.split(":", 1)
                    declaracoes[propriedade.strip()] = valor.strip()
        posicao = fim + 1
    return declaracoes


def test_cadastro_rola_no_computador_em_vez_de_cortar_o_botao():
    css = (RAIZ / "web/assets/styles.css").read_text()
    dialogo = declaracoes_do_css(css, ".signup-dialog")
    limite = dialogo["max-height"]

    for coluna in (".signup-dialog .dialog-intro", ".signup-dialog .dialog-form-area"):
        regra = declaracoes_do_css(css, coluna, media="@media (width > 760px)")
        assert regra.get("max-height") == limite
        assert regra.get("overflow-y") == "auto"
    assert dialogo["overflow"] == "hidden"
    assert limite == "var(--signup-dialog-max-height)"
    assert dialogo["--signup-dialog-max-height"] == "min(780px, calc(100dvh - 28px))"
    assert declaracoes_do_css(css, ".dialog-shell")["min-height"] == f"min(650px, {limite})"
    assert declaracoes_do_css(css, ".dialog-form-area")["position"] == "relative"


def test_cabecalho_do_celular_cabe_numa_linha_e_guarda_o_resto_no_menu():
    css = (RAIZ / "web/assets/styles.css").read_text()
    celular = "@media (max-width: 580px)"
    sem_navegacao = "@media (max-width: 980px)"
    tela_larga = "@media (min-width: 981px)"

    assert declaracoes_do_css(css, ".menu-toggle")["display"] == "none"
    assert declaracoes_do_css(css, ".menu-toggle", media=sem_navegacao)["display"] == "grid"
    assert declaracoes_do_css(css, ".menu-celular", media=tela_larga)["display"] == "none"
    assert declaracoes_do_css(css, ".header-login", media=celular)["display"] == "none"
    assert declaracoes_do_css(css, ".header-actions > .button", media=celular)["display"] == "none"
    assert "grid-column" not in declaracoes_do_css(css, ".header-actions > .button", media=celular)
    assert declaracoes_do_css(css, ".menu-celular-acoes")["display"] == "none"
    assert declaracoes_do_css(css, ".menu-celular-acoes", media=celular)["display"] == "grid"
    assert declaracoes_do_css(css, ".atalho-da-conta")["display"] == "none"
    assert declaracoes_do_css(css, ".atalho-da-conta", media=celular)["display"] == "grid"


def _regras_das_telas_estreitas(css):
    regras = []
    for abertura in re.finditer(r"@media \(max-width: \d+px\) \{", css):
        profundidade = 1
        posicao = abertura.end()
        while profundidade:
            if css[posicao] == "{":
                profundidade += 1
            elif css[posicao] == "}":
                profundidade -= 1
            posicao += 1
        corpo = css[abertura.end() : posicao - 1]
        regras += [
            (seletores.strip(), declaracoes)
            for seletores, declaracoes in re.findall(r"([^{}]+)\{([^{}]*)\}", corpo)
        ]
    return regras


def _alcanca_a_navegacao_da_conta(seletor):
    compostos = re.split(r"\s*[>+~]\s*|\s+", seletor.strip())
    sujeito = compostos[-1]
    if re.search(r"(\.account-(nav|sidebar|sidebar-inner|shell)|#account-page)(?![\w-])", sujeito):
        return True
    return re.match(r"a(?![\w-])", sujeito) is not None and any(
        ".account-nav" in composto for composto in compostos[:-1]
    )


def test_navegacao_da_conta_segue_visivel_no_celular_com_as_quatro_secoes():
    html = (RAIZ / "web/index.html").read_text()
    css = (RAIZ / "web/assets/styles.css").read_text()
    navegacao = re.search(r'<nav class="account-nav"[^>]*>(.*?)</nav>', html, re.S).group(1)

    assert re.findall(r'<a [^>]*href="#([\w-]+)"', navegacao) == [
        "account-overview-panel",
        "account-delivery-panel",
        "account-data-panel",
        "account-privacy-panel",
    ]
    regras_que_escondem = [
        seletores
        for seletores, declaracoes in _regras_das_telas_estreitas(css)
        if re.search(r"display:\s*none|visibility:\s*hidden", declaracoes)
        and any(_alcanca_a_navegacao_da_conta(seletor) for seletor in seletores.split(","))
    ]
    assert regras_que_escondem == []


def test_navegacao_da_conta_no_celular_rola_sozinha_sem_alargar_a_pagina():
    css = (RAIZ / "web/assets/styles.css").read_text()
    regras = _regras_das_telas_estreitas(css)
    navegacao = " ".join(
        declaracoes for seletores, declaracoes in regras if seletores == ".account-nav"
    )
    alturas_dos_links = [
        int(altura)
        for seletores, declaracoes in regras
        if seletores == ".account-nav a"
        for altura in re.findall(r"min-height:\s*(\d+)px", declaracoes)
    ]

    assert "overflow-x: auto" in navegacao
    assert re.search(r"\n\.account-nav a \{[^}]*min-height: 44px", css)
    assert all(altura >= 44 for altura in alturas_dos_links)


def test_abas_da_conta_dividem_a_largura_do_celular_com_rotulos_curtos():
    html = (RAIZ / "web/index.html").read_text()
    css = (RAIZ / "web/assets/styles.css").read_text()
    navegacao = re.search(r'<nav class="account-nav"[^>]*>(.*?)</nav>', html, re.S).group(1)
    rotulos = re.findall(r"<a [^>]*>([^<]+)</a>", navegacao)
    links_no_celular = " ".join(
        declaracoes
        for seletores, declaracoes in _regras_das_telas_estreitas(css)
        if seletores == ".account-nav a"
    )

    assert rotulos == ["Perfil", "Entregas", "Dados", "Privacidade"]
    assert "flex: 1 1 auto" in links_no_celular
    assert "justify-content: center" in links_no_celular


def test_excluir_conta_no_painel_e_contorno_e_so_a_confirmacao_e_vermelha_cheia():
    html = (RAIZ / "web/index.html").read_text()
    botao = re.search(r'<button [^>]*id="delete-account"[^>]*>', html).group(0)
    confirmar = re.search(r'<button [^>]*id="account-confirm-yes"[^>]*>', html).group(0)

    assert "button-danger-ghost" in botao
    assert re.search(r'class="button button-danger"', confirmar)


def test_texto_corrido_da_conta_tem_ao_menos_14px():
    css = (RAIZ / "web/assets/styles.css").read_text()
    textos_corridos = (
        ".account-section-heading > span",
        ".account-danger-row p",
        ".account-email-setting > span",
        "#account-content .account-schedule",
        ".account-settings .account-actions .button",
        ".account-profile-card > .button, .account-delivery-card > .button",
        ".button-danger, .button-danger-ghost",
    )

    for seletor in textos_corridos:
        regra = re.search(rf"\n{re.escape(seletor)} \{{([^}}]*)\}}", css)
        assert regra, seletor
        tamanho = int(re.search(r"font-size:\s*(\d+)px", regra.group(1)).group(1))
        assert tamanho >= 14, seletor


def test_painel_da_conta_oferece_editar_pausar_desvincular_e_excluir():
    html = (RAIZ / "web/index.html").read_text()

    for controle in ("edit-profile", "toggle-deliveries", "unlink-telegram", "delete-account"):
        assert f'id="{controle}"' in html


def test_acao_destrutiva_pede_confirmacao_antes():
    javascript = (RAIZ / "web/assets/app.js").read_text()

    assert "pedirConfirmacao(" in javascript
    assert "#account-confirm-yes" in javascript


def test_exclusao_diz_a_verdade_sobre_os_60_dias_e_o_arrependimento():
    javascript = (RAIZ / "web/assets/app.js").read_text()
    html = (RAIZ / "web/index.html").read_text()

    assert "Não dá para desfazer" not in javascript
    assert "Seus dados foram apagados" not in javascript
    assert "As entregas param na hora" in javascript
    assert "entre aqui de novo para cancelar" in javascript
    assert 'rpc("cancelar_exclusao_da_minha_conta")' in javascript
    assert 'id="cancel-deletion"' in html


def test_exclusao_e_desvinculo_passam_pelas_funcoes_do_banco():
    javascript = (RAIZ / "web/assets/app.js").read_text()

    assert 'rpc("desvincular_meu_telegram")' in javascript
    assert 'rpc("excluir_minha_conta")' in javascript


def test_edicao_dispensa_as_credenciais_de_quem_ja_tem_sessao():
    javascript = (RAIZ / "web/assets/app.js").read_text()

    assert "function entrarNoModoEdicao()" in javascript
    assert "form.elements.senha.required = false" in javascript


def test_perfil_pausado_que_revincula_nao_diz_que_esta_ativo():
    javascript = (RAIZ / "web/assets/app.js").read_text()

    assert "if (profile?.telegram_chat_id) showActivation(profile)" not in javascript
    assert javascript.count("mostrarEstadoDoPerfil(profile)") >= 2


def test_sessao_perdida_no_meio_avisa_em_vez_de_falhar_calado():
    javascript = (RAIZ / "web/assets/app.js").read_text()

    assert "MENSAGEM_SEM_SESSAO" in javascript
    assert "MENSAGEM_SEM_PERFIL" in javascript
    assert "if (editandoPerfilExistente && !existingSession) {" in javascript


def test_pedir_exclusao_mantem_a_sessao_para_a_pessoa_poder_cancelar():
    javascript = (RAIZ / "web/assets/app.js").read_text()
    trecho = javascript[javascript.index('rpc("excluir_minha_conta")') :][:600]

    assert "signOut" not in trecho


SELO_DA_ADZUNA = (
    '<span class="jobs-by-adzuna">'
    '<a href="https://www.adzuna.com.br" target="_blank" rel="noopener" '
    'aria-label="Jobs (abre em outra aba)">Jobs</a> by '
    '<a href="https://www.adzuna.com.br" target="_blank" rel="noopener" '
    'aria-label="Adzuna (abre em outra aba)">'
    '<img src="assets/adzuna-logo.png" alt="Adzuna" width="87" height="23" /></a></span>'
)


def test_site_nao_cita_a_gupy():
    html = (RAIZ / "web/index.html").read_text()

    assert "gupy" not in html.lower()
    assert "Gupy" not in (RAIZ / "web/privacidade.html").read_text()
    assert "Gupy" not in (RAIZ / "docs/politica-de-privacidade.md").read_text()


def test_faixa_abaixo_do_hero_mostra_as_areas_e_nao_marcas():
    html = (RAIZ / "web/index.html").read_text()
    css = (RAIZ / "web/assets/styles.css").read_text()
    faixa = html[html.index('class="areas-strip"') :]
    faixa = faixa[: faixa.index("</section>")]

    assert "proof-strip" not in html
    assert "O Radar atende estudantes de todas estas áreas" in faixa
    assert "<span>ADZUNA</span>" not in faixa
    assert "<span>GEMINI</span>" not in faixa
    assert (
        "min-height: calc(100svh - var(--altura-do-cabecalho) - var(--espaco-da-frase-das-areas))"
        in css
    )
    reduzida = css[css.index("@media (prefers-reduced-motion: reduce)") :]
    assert ".areas-track { flex-wrap: wrap;" in reduzida
    assert "deslizar-areas" not in css


def test_fonte_da_faq_leva_o_selo_jobs_by_adzuna():
    html = (RAIZ / "web/index.html").read_text()
    css = (RAIZ / "web/assets/styles.css").read_text()
    faq = html[html.index('id="faq"') :]

    assert html.count(SELO_DA_ADZUNA) == 1
    assert SELO_DA_ADZUNA in faq
    assert "Fonte: Adzuna" not in html
    assert ".jobs-by-adzuna { display: inline-flex; align-items: center; gap: 4px;" in css
    assert "min-width: 116px; min-height: 23px;" in css
    assert (RAIZ / "web/assets/adzuna-logo.png").exists()


def test_vagas_de_exemplo_do_chat_levam_a_atribuicao_em_texto_como_no_telegram():
    html = (RAIZ / "web/index.html").read_text()
    chat = html[html.index('class="telegram-chat"') :]
    chat = chat[: chat.index("chat-message-footer")]
    atribuicao = (
        '<a href="https://www.adzuna.com.br" target="_blank" rel="noopener" '
        'aria-label="Jobs (abre em outra aba)">Jobs</a> by '
        '<a href="https://www.adzuna.com.br" target="_blank" rel="noopener" '
        'aria-label="Adzuna (abre em outra aba)">Adzuna</a>'
    )

    assert chat.count(atribuicao) == 2
    assert "adzuna-logo.png" not in chat


def test_card_de_precos_nao_promete_duas_fontes_de_vagas():
    html = (RAIZ / "web/index.html").read_text()

    assert "duas fontes" not in html.lower()
    assert "Busca diária de vagas na Adzuna" in html


def test_politica_de_privacidade_diz_os_prazos_do_cadastro_nao_confirmado():
    for arquivo in ("docs/politica-de-privacidade.md", "web/privacidade.html"):
        texto = " ".join((RAIZ / arquivo).read_text().split())

        assert (
            f"é apagado pela rotina diária {DIAS_ATE_APAGAR_CADASTRO_PENDENTE} dias depois do envio"
            in texto
        ), arquivo
        assert "Pedir um novo link de confirmação também o descarta" in texto, arquivo
        assert (
            f"é apagada {DIAS_ATE_APAGAR_CONTA_NAO_CONFIRMADA} dias depois do último link enviado"
            in texto
        ), arquivo


def test_faq_da_landing_diz_o_prazo_para_cancelar_a_exclusao():
    carencia = Settings.model_fields["dias_ate_apagar_conta_excluida"].default
    html = " ".join((RAIZ / "web/index.html").read_text().split())

    assert f"você tem {carencia} dias para cancelar antes que isso vire definitivo" in html


def test_politica_de_privacidade_diz_a_carencia_da_conta_excluida():
    carencia = Settings.model_fields["dias_ate_apagar_conta_excluida"].default

    for arquivo in ("docs/politica-de-privacidade.md", "web/privacidade.html"):
        texto = " ".join((RAIZ / arquivo).read_text().split())

        assert f"O prazo de {carencia} dias permite cancelar o pedido" in texto, arquivo


DOCUMENTOS_LEGAIS = (
    ("docs/politica-de-privacidade.md", "web/privacidade.html"),
    ("docs/termos-de-uso.md", "web/termos.html"),
)

PAGINAS_DO_SITE = ("web/index.html", "web/privacidade.html", "web/termos.html")

CODIGO_DO_SITE = ("web/assets/app.js", "web/config.js")

FORNECEDOR_DE_CADA_HOST = {
    "fonts.googleapis.com": "fonts.googleapis.com",
    "fonts.gstatic.com": "fonts.gstatic.com",
    "cdn.jsdelivr.net": "cdn.jsdelivr.net",
    "challenges.cloudflare.com": "challenges.cloudflare.com",
    "xrhvjwemmylwbqgluebc.supabase.co": "Supabase",
}


def _frases(bloco: str) -> list[str]:
    texto = " ".join(bloco.split())
    return [frase for frase in re.split(r"(?<=[.!?])\s+(?=[A-ZÀ-Ý“])", texto) if frase]


def _frases_do_markdown(arquivo: str) -> list[str]:
    linhas = (RAIZ / arquivo).read_text().splitlines()
    primeira_secao = next(indice for indice, linha in enumerate(linhas) if linha.startswith("## "))
    blocos: list[str] = []
    bloco: list[str] = []
    for linha in linhas[primeira_secao:]:
        if not linha.strip() or linha.startswith("## ") or linha.startswith("- "):
            if bloco:
                blocos.append(" ".join(bloco))
            bloco = []
        if linha.strip() and not linha.startswith("## "):
            bloco.append(re.sub(r"^- \*\*[^*]+[.:]\*\*\s*", "", linha))
    if bloco:
        blocos.append(" ".join(bloco))
    sem_marcacao = [
        re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", texto).replace("**", "").replace("`", "")
        for texto in blocos
    ]
    return [frase for texto in sem_marcacao for frase in _frases(texto)]


def _frases_do_html(arquivo: str) -> list[str]:
    pagina = (RAIZ / arquivo).read_text()
    paragrafos = [
        marcacao_html.unescape(re.sub(r"<[^>]+>", "", paragrafo))
        for secao in re.findall(r'<section class="legal-section">(.*?)</section>', pagina, re.S)
        for paragrafo in re.findall(r"<p>(.*?)</p>", secao, re.S)
    ]
    return [frase for paragrafo in paragrafos for frase in _frases(paragrafo)]


def _inicial_minuscula(frase: str) -> str:
    return frase[0].lower() + frase[1:]


def _hosts_contatados_pelo_site() -> set[str]:
    hosts: set[str] = set()
    for pagina in PAGINAS_DO_SITE:
        marcacao = (RAIZ / pagina).read_text()
        for elemento in re.findall(r"<(?:link|script|img|iframe)\b[^>]*>", marcacao):
            hosts |= set(re.findall(r'(?:src|href)="https://([^/"]+)', elemento))
    for arquivo in CODIGO_DO_SITE:
        codigo = (RAIZ / arquivo).read_text()
        hosts |= set(re.findall(r'(?:\.src|Url|fetch\()\s*[:=]?\s*"https://([^/"]+)', codigo))
    return hosts


def test_paginas_legais_repetem_frase_a_frase_o_proprio_markdown():
    for arquivo, pagina in DOCUMENTOS_LEGAIS:
        do_markdown = [_inicial_minuscula(frase) for frase in _frases_do_markdown(arquivo)]
        da_pagina = [_inicial_minuscula(frase) for frase in _frases_do_html(pagina)]

        assert do_markdown, arquivo
        assert do_markdown == da_pagina, pagina


def test_politica_nomeia_todo_host_que_o_site_contata_ao_carregar():
    politica = {
        arquivo: " ".join((RAIZ / arquivo).read_text().split())
        for arquivo in ("docs/politica-de-privacidade.md", "web/privacidade.html")
    }
    hosts = _hosts_contatados_pelo_site()

    assert hosts
    for host in hosts:
        assert host in FORNECEDOR_DE_CADA_HOST, host
        for arquivo, texto in politica.items():
            assert FORNECEDOR_DE_CADA_HOST[host] in texto, (arquivo, host)


def test_landing_nao_usa_garimpar():
    html = (RAIZ / "web/index.html").read_text()

    assert "garimp" not in html.lower()


def test_cadastro_diz_que_area_marcada_e_filtro_e_que_presencial_nao_recebe_remota():
    html = (RAIZ / "web/index.html").read_text()

    assert "Chegam as vagas das áreas que você marcar" in html
    assert "fora de computação, num dia sem nenhuma delas, chegam até 3 do seu curso" in html
    assert "Só chegam vagas das áreas que você marcar." not in html
    assert "ganham prioridade; fora delas, a nota cai" not in html
    assert "Vagas remotas, de qualquer lugar, só entram se você não escolher presencial." in html
