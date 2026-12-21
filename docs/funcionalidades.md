# Funcionalidades do Radar de Estágio

Catálogo conferido com o código da `main` em 16/10/2026. Destina-se aos integrantes,
estudantes e desenvolvedores. “Implementado” significa que existe código; a disponibilidade
pública depende da configuração e publicação descritas no [guia](guia-publicacao-e-piloto.md).
O catálogo não garante vaga, aprovação em processo seletivo ou cobertura de todos os portais.

## Navegação

- [Para quem usa](#para-quem-usa) — conta, recomendações e controle dos dados.
- [Respostas de feedback](#as-sete-respostas-de-feedback) — opções e efeito no ranking.
- [Para desenvolvedores e operação](#para-desenvolvedores-e-operação) — coleta, IA, entrega e segurança.
- [Comandos](#comandos) — a CLI, detalhada no [guia de desenvolvimento](desenvolvimento.md).
- [Configuração e manutenção](#configuração-e-manutenção).
- [Fora do escopo](#o-que-não-está-incluído).
- [Estado de disponibilização](#estado-de-disponibilização).

---

## Para quem usa

### Apresentação e demonstração

A landing apresenta estágios de diferentes áreas, até sete recomendações explicadas no
Telegram quando houver compatibilidade e gratuidade durante o piloto. A candidatura ocorre
na fonte; não há promessa de contratação ou cobertura de todos os anúncios.
O cartão é um exemplo fictício identificado como ilustrativo, com nota, requisitos a
conferir e diferenciais que a vaga cita. “Publicada hoje” é texto estático desse exemplo, escolhido na revisão de 08/09
para evitar data fixa envelhecida; não é data de anúncio real nem consulta dinâmica.
Abaixo do hero, uma faixa mostra as 12 áreas do catálogo como ícones; clicar numa abre o
cadastro com os cursos dela. A landing não exibe marcas de empresas. A FAQ usa `details/summary` nativo
e explica cobertura, vínculo, dias sem vaga, candidatura e controles da conta.

Um botão no cabeçalho alterna entre tema claro e escuro, com sol no claro e lua no escuro. O
site começa no claro, e a escolha do botão fica guardada no navegador: vale ao recarregar, ao
voltar outro dia e também nos Termos e na Privacidade.

### Conta e acesso

#### 01. Cadastro por e-mail e senha

Informar curso, período, habilidades, áreas, cidade e modalidade e, no último passo, e-mail e
senha. O curso é escolhido numa lista dos cursos do catálogo, filtrada conforme a digitação, ou
digitado livremente quando não está nela. Quem já tem conta escolhe "Entrar" e vê só o passo
da conta; quem edita o perfil depois do login não passa por ele. A barra de progresso é
(posição + 1) / (total + 1), então nunca parte de 0%, e o passo da conta se chama "Último passo:
crie sua conta para ativar seu Radar".

**Condições e limites:** Confirmação de e-mail mantida; a conta só é criada no envio do último
passo, nunca ao avançar entre etapas; interface pública depende da hospedagem. Fechar o cadastro
guarda o rascunho na memória da página, sem senha nem e-mail, e ele só reabre para a mesma
pessoa; trocar de conta ou de sessão limpa tudo.

#### 02. Preferências

Selecionar uma cidade da lista de municípios do IBGE, sugerida conforme a digitação, e uma
modalidade; várias habilidades e áreas. As áreas oferecidas são as do curso informado, e "Ainda não
quero informar habilidades" segue sem nenhuma. Responder, se quiser, se é pessoa com deficiência
(PCD): com sim, vagas para PCD que combinam com o perfil vêm primeiro; com não, vagas exclusivas
para PCD deixam de chegar; "Prefiro não informar", o padrão, mantém a entrega como antes.

**Condições e limites:** Modalidades: remoto, presencial, híbrido ou indiferente. Até 50
habilidades de até 100 caracteres. Lista vazia significa habilidade não informada, não incapacidade:
a vaga continua sendo avaliada pelos demais critérios. Curso sem área conhecida não recebe
sugestões de habilidade e ganha um aviso, na etapa de habilidades, de que as vagas ficam menos
precisas e de que vale escolher o nome na lista; a digitação livre continua valendo. Pontuação nas
pontas, complemento depois de vírgula, hífen ou parênteses ("Direito, UERJ") e abreviação no
começo ("Eng. Civil", "Adm. Pública", "C. Contábeis") não impedem o reconhecimento. Cidade fora da lista não avança; se a
lista não carregar, o texto digitado vale e o formulário avisa. Vaga de outra cidade da mesma
região imediata do IBGE conta como da cidade (Niterói e Rio, por exemplo), com meia pontuação de
localização.

#### 03. Aceite e e-mails opcionais

Aceitar documentos e escolher separadamente comunicações opcionais.

**Condições e limites:** Opção de e-mails começa desmarcada; versão e data do aceite ficam registradas.

#### 04. Revelar senha

Conferir o que foi digitado.

**Condições e limites:** Controle visual do formulário.

#### 05. Confirmação entre aparelhos

Retomar com o perfil salvo no cadastro.

**Condições e limites:** Perfil preservado no banco só para o primeiro link e por 2 dias; testar
jornada real após publicação.

#### 06. Reenvio de confirmação

Corrigir o e-mail informado para a tentativa de reenvio e solicitar outro link.

**Condições e limites:** Espera de um minuto; não altera automaticamente o endereço da conta original.
O novo link, pedido aqui ou refazendo o cadastro, descarta o perfil enviado, e quem confirma o
preenche de novo; conta sem confirmação é apagada 30 dias depois do último link.

#### 07. Recuperação de senha

Pedir e-mail de recuperação e definir senha nova.

**Condições e limites:** Depende do SMTP e retorno autorizado do Auth.

#### 08. Login e saída

Acessar e encerrar sessão no painel.

**Condições e limites:** Login social não está implementado na interface.

### Telegram e recomendações

#### 09. Vincular Telegram

Abrir o bot pelo link pessoal e confirmar Start.

**Condições e limites:** Token de uso único; um chat não pode pertencer a duas contas. A
resposta do vínculo só diz "a primeira busca já começou" depois de o disparo sair; na janela
das 06:23 às 07:23, com o disparo recusado ou sem o token, diz que a lista chega com a execução
da manhã ou a próxima diária, e nunca promete vaga todos os dias. Texto livre de
chat vinculado recebe "Recebemos sua mensagem; a equipe lê todas" e vai ao chat de operação, se
ele estiver configurado; sem isso a resposta aponta o e-mail de contato. Chat não vinculado
continua recebendo a instrução de vínculo.

#### 10. Primeira busca após vínculo

Solicitar uma execução apenas para o perfil recém-vinculado.

**Condições e limites:** Entre 06:23 e 07:23 de Brasília aguarda o diário; depende do dispatch.
A primeira entrega só conta como feita depois que a mensagem chega: se a coleta falha, a cota
acaba ou a mensagem é segurada, a pessoa segue pendente e a próxima execução, imediata ou
diária, a atende.

#### 11. Recomendações diárias

Receber as melhores vagas novas compatíveis encontradas.

**Condições e limites:** Horário operacional registrado: 07:23; quantidade configurável, não garantida.

#### 12. Explicação da recomendação

Ver nota, requisitos atendidos, requisitos a conferir, diferenciais que a vaga cita e o
perfil não tem, pontos e alertas disponíveis. Vaga afirmativa avisa a quais grupos se destina, e
vaga para PCD enviada a quem é PCD diz isso nos pontos a favor.

**Condições e limites:** Desejáveis ausentes não são cobrados; listas longas mostram até oito itens e “e mais N”.

#### 13. Abrir vaga

Ir à página de origem para ler e se candidatar.

**Condições e limites:** Candidatura acontece fora do Radar; a fonte pode encerrar ou alterar a vaga,
e o Radar não sabe quando isso acontece, porque a Adzuna segue listando o anúncio.

#### 14. Feedback individual

Tocar no número e responder sobre aquela vaga.

**Condições e limites:** Abre título, empresa e sete opções; exige envio persistido e conta/chat válidos.
"Vaga encerrada" tira a vaga e as republicações dela das próximas entregas de quem marcou. Das de
todos, só se a pessoa abriu a vaga pelo link, não excluiu a conta e a marcação está entre as três
primeiras dela nos últimos 30 dias, e a republicação só sai se for da mesma empresa ou de empresa
sem nome; quem a recebeu no mesmo envio não é protegido.

No dia seguinte a uma abertura sem resposta, o Radar pergunta "Ontem você abriu título —
empresa. E aí?" com Me candidatei (grava `candidatura_iniciada`, que conta como vaga útil),
Não serviu (troca a pergunta pelos seis motivos) e Ainda vou ver (só fecha a pergunta). No
máximo uma por pessoa por dia, depois da mensagem de recomendações, e a falha dela só aparece
como aviso no resumo. A candidatura é declarada pela pessoa, não observada, e "Ainda vou ver" não
deixa registro.

#### 15. Corrigir feedback

Reabrir o número e escolher outra resposta.

**Condições e limites:** Pode abrir perguntas simultâneas; métricas usam a última resposta por recomendação.

### Controle dos seus dados e entregas

#### 16. Editar perfil

Atualizar informações e preferências para novas recomendações.

**Condições e limites:** Não muda mensagens já entregues.

#### 17. Pausar e retomar

Controlar futuras entregas. Depois de pausar, uma pergunta opcional oferece cinco motivos e a
opção de pular.

**Condições e limites:** Links antigos continuam navegáveis sem registrar eventos enquanto pausado.
Pausar de novo menos de um dia depois da última pausa registrada muda o estado e o motivo, mas
não grava outro evento de pausa.
A resposta é opcional, não bloqueia a pausa e não é pedida para pausa automática por falha de
envio. O motivo guarda só a pausa atual e é apagado ao retomar.

#### 18. Desvincular Telegram

Soltar o chat e invalidar o link antigo de vínculo.

**Condições e limites:** Precisa vincular novamente para voltar a receber.

#### 19. Revogar e-mails opcionais

Alterar a preferência no painel.

**Condições e limites:** Não há campanha de e-mails opcionais implementada.

#### 20. Baixar dados

Exportar os próprios dados em JSON.

**Condições e limites:** RPC autenticada, sem credenciais de acesso.

#### 21. Excluir conta com arrependimento

Parar entregas, soltar o chat e agendar apagamento.

**Condições e limites:** Prazo configurado de 60 dias; limpeza depende do job.

#### 22. Cancelar exclusão

Desfazer a solicitação dentro da carência.

**Condições e limites:** Preserva pausa anterior e exige novo vínculo do Telegram.

#### 23. Aviso sem vagas

Saber que a busca ocorreu sem recomendação adequada.

**Condições e limites:** Após silêncio prolongado, sugere ampliar preferências na própria mensagem.

#### 24. Excluir conta sem perfil

Apagar na hora uma conta confirmada que ainda não completou o perfil.

**Condições e limites:** Oferecido sob o formulário de completar o perfil; apaga a conta, o
cadastro pendente e os eventos das sessões dela, sem carência, e encerra a sessão. Conta com
perfil usa a exclusão com arrependimento.

---

## As sete respostas de feedback

- **👍 Essa serviu**: `vaga_util`.
- **👎 A nota não fez sentido**: `vaga_irrelevante`, `motivo_nota`.
- **👎 Não é da minha área**: `vaga_irrelevante`, `motivo_area`.
- **👎 Pedem demais**: `vaga_irrelevante`, `motivo_exigencia`.
- **👎 Local ou modalidade**: `vaga_irrelevante`, `motivo_logistica`.
- **👎 Já vi essa**: `vaga_irrelevante`, `motivo_repetida`.
- **👎 Vaga encerrada**: `vaga_irrelevante`, `motivo_encerrada`.

Na personalização atual, “Já vi essa” ajuda a filtrar republicações. Duas ou mais recusas de
área nos últimos 30 dias retiram o fator de interesse daquela subárea para o usuário, com
teto e aviso específicos. “Vaga encerrada” tira a vaga de quem marcou e, nas condições do item
14, dos outros. Os demais motivos alimentam análise; positivo não reajusta o ranking
automaticamente. Regras e métricas têm finalidades diferentes. A pergunta do dia seguinte usa
os seis motivos negativos em "Não serviu" e grava `candidatura_iniciada` em "Me candidatei".

---

## Para desenvolvedores e operação

### Coleta e qualidade das vagas

#### 01. Coleta por múltiplas fontes

Adzuna por padrão (a Gupy saiu em 12/09 pelos termos de uso, e desde 16/11 `gupy` em `FONTES` é
recusada na configuração), no máximo 25 requisições por
minuto e parada no limite do dia, da semana ou do mês; buscas consideram a cidade de cada perfil presencial, híbrido ou
indiferente e a maior cidade da região imediata dela. Perfil remoto não acrescenta cidade à busca.
Quando algum perfil não é presencial, a Adzuna faz também três buscas nacionais por "home office",
"100% remoto" e "trabalho remoto", depois das outras (01/12/2026); falha nelas fica no log e não
torna a coleta incompleta.

**Código de referência:** `radar/collectors/`.

#### 02. Jooble opcional

Coletor pronto e desligado por padrão; exige `JOOBLE_API_KEY` e inclusão em `FONTES`, que em
produção é uma variável do repositório. Busca só "estágio" em cada cidade de busca e no país, com
até 5 páginas de 100 por região, e para no saldo das 100 requisições diárias da chave; a entrega
imediata guarda o que o diário ainda vai gastar. Cada vaga traz o domínio de origem que a Jooble
informa, e a que vem de gupy.io, linkedin.com ou emprego.pt é descartada no coletor. Com a fonte
ligada, o resumo de operação mostra as requisições do dia e avisa quando a cota esgota ou quando
a fonte falha, inteira ou no meio (16/11/2026). O mesmo anúncio vindo também da Adzuna fica com a
cópia da Adzuna.

**Condições e limites:** A Jooble só dá um trecho da descrição, então a vaga leva a nota limitada
a 60, e a página da vaga no site da Jooble nunca é lida. Os termos da API não estão publicados e
a pergunta à Jooble está pendente. O que não foi medido está nas
[decisões do motor](decisoes-do-motor.md#jooble-16112026).

**Código de referência:** `radar/collectors/jooble.py`, `radar/collectors/cota.py`,
`radar/cota.py`, `radar/filtering/origem.py`, `radar/settings.py`.

#### 03. Tolerância a fonte indisponível

Composto continua com fontes que responderam; falha se nenhuma responder.

**Código de referência:** `radar/collectors/composto.py`.

#### 04. Deduplicação

Une duplicatas e filtra republicações, incluindo histórico recente do usuário.

**Condições e limites:** Une mesmo título, empresa e cidade com estado; com empresa não informada ou
confidencial, exige também a mesma descrição. "C#", "C++" e "C" são títulos diferentes. O sufixo de
estado no fim do título (" - RJ") não separa a vaga, e o trecho da Jooble ou o anúncio com menos de
20 palavras, com o mesmo título, cidade e empresa, é a mesma vaga da Adzuna ou de um envio anterior,
desde que o título tenha ao menos duas palavras além de "estágio" e preposições (30/11/2026). Com o
mesmo título e cidade, outro nome de empresa não separa a vaga quando o texto inteiro é 80% igual
ou o trecho da Jooble está todo no anúncio da outra fonte, e o título que a fonte trouxe sem as
letras acentuadas é comparado com o original (21/12/2026). Agência com nome
que anuncia vagas de clientes com o mesmo título ainda pode juntar vagas distintas, e agência que
republica com o próprio nome a vaga de outra empresa com outro título ou texto reescrito ainda
chega duas vezes.

**Código de referência:** `radar/filtering/duplicatas.py`.

#### 05. Pré-filtro

Regras de estágio, área do curso, localização e elegibilidade reduzem candidatos à IA. Vaga
exclusiva para PCD sai para quem respondeu que não é PCD; vaga afirmativa para vários grupos fica.
Vaga sem empresa identificada ("Empresa não informada", "Confidencial") sai para todos desde
30/11/2026, e o anúncio cuja descrição só repete o título, com menos de 10 palavras além dele,
desde 21/12/2026.
Vaga de título genérico fica para quem tem o curso citado com contexto de formação na descrição,
inclusive depois de rótulo como "Cursos aceitos:" ou "Formação acadêmica:". Desde 10/12/2026
o resumo de operação conta os descartes por motivo, por par de vaga e perfil, sem contar a vaga
exclusiva para PCD.

**Código de referência:** `radar/filtering/prefiltro.py`.

#### 06. Enriquecimento e corte por origem

Tenta obter descrição mais completa antes da extração e lê, na mesma página, de qual parceiro da
Adzuna o anúncio veio. Vaga que a Adzuna recebe do emprego.pt, que mantém com candidatura ativa
anúncios brasileiros vencidos, sai antes da extração e não chega a ninguém (16/11/2026). Desde
17/11 a página é lida para toda vaga da Adzuna candidata, inclusive a de descrição curta e a
`/land/ad/` (lida em `/details/`), e a vaga da Adzuna sem origem identificada também sai. O resumo
de operação diz quantas saíram por cada motivo, avisa quando mais da metade das páginas lidas veio
sem origem e mostra quantas páginas da Adzuna não puderam ser lidas; o log diz o código HTTP de
cada uma desde 10/12.

**Condições e limites:** Se a maioria das candidatas da Adzuna sair sem origem, a coleta conta
como incompleta e segura a mensagem de quem ficou sem vaga; quem perdeu uma candidata por página
não lida e ficou sem vaga também tem a mensagem segurada. A origem não é gravada no banco. Os
demais limites estão nas [decisões do motor](decisoes-do-motor.md#anúncios-vencidos-do-empregopt-16112026).

**Código de referência:** `radar/matching/enriquecimento.py`, `radar/filtering/origem.py`.

### Extração e personalização

#### 07. Extração de fatos por IA

Gemini API ou adapter local AGY; lotes, tentativas e recuperação parcial.

**Código de referência:** `radar/matching/`.

#### 08. Reuso de extração

Uma extração por vaga compartilhada entre perfis. Ela registra se leu a descrição completa, e a
nota limitada a 60 por descrição incompleta segue esse registro.

**Condições e limites:** Novas vagas elegíveis ainda podem consumir IA, e a vaga extraída sobre a
descrição cortada volta à IA uma vez quando a completa chega. Extração anterior a 16/09/2026 não
tem o registro e segue a descrição do dia.

#### 09. Nota determinística

Python compara curso, período, habilidades, área, interesses e logística.

**Condições e limites:** Só entra na mensagem vaga com nota 55 ou mais (40 até 30/11/2026, 60 em
30/11).
Ficam em 35, abaixo do corte: curso de outra área, período abaixo do mínimo, vaga fora das áreas
de interesse marcadas (inclusive outra subárea do mesmo campo) e previsão de formatura fora da
janela pedida pela vaga, quando a duração do curso é conhecida, e vaga que exige morar num
município onde a pessoa não mora (bairro não conta; 02/12/2026). Ficam em 30: modalidade
incompatível (presencial para quem é remoto e remota para quem é presencial) e vaga de outra cidade
que não declara trabalho remoto. Para quem é de computação, "informática" conta como atendida.
Num dia sem nenhuma vaga das áreas marcadas, até 3 de outra subárea do curso chegam com a nota de
quem não marcou área e o aviso "Fora das áreas que você marcou"; computação fica sem essa reserva
(01/12/2026). Desde 02/12, entra também a vaga do curso sem subárea identificada, com o aviso
"Sem área identificada no anúncio". Modalidade lida num parêntese que o trecho da fonte cortou no
começo não conta.
**Código de referência:** `radar/matching/avaliacoes.py`, `compatibilidade.py`, `reserva.py`.

#### 10. Histórico por perfil

Persistência de avaliações, envios e recusas no PostgreSQL.

**Código de referência:** `radar/storage/postgres.py`.

### Entrega e interações

#### 11. Atendimento concorrente

Advisory lock por perfil, seguido de releitura do histórico.

**Condições e limites:** Não torna Telegram e banco uma transação atômica.

#### 12. Revalidação de privacidade

Confere destinatário antes do envio; falha de leitura bloqueia e aparece no resumo.

**Código de referência:** `radar/pipeline.py`.

#### 13. Entrega Telegram

HTML escapado, divisão de mensagem e teclado na última parte.

**Código de referência:** `radar/notification/`.

#### 14. Feedback via webhook

Valida token/chat/perfil e grava antes de tentar apagar a pergunta.

**Condições e limites:** Falhas cosméticas após insert não provocam HTTP 500.

#### 15. Rastreamento

Token em `ir`, redirecionamento 302 sem cache e evento de abertura.

**Condições e limites:** O banco grava só a primeira abertura de cada envio; as seguintes
redirecionam normalmente, sem linha nova (`0028`).

**Código de referência:** `HEAD` não registra; exclusão bloqueia navegação.

### Segurança e operação

#### 16. Auth e isolamento

Supabase Auth, RLS, grants e RPCs limitadas ao dono.

**Código de referência:** `supabase/migrations/`, `web/assets/app.js`.

#### 17. Antiabuso

Turnstile no cadastro, no login, no reenvio da confirmação e na recuperação de senha, ligado
no site e no Supabase em 03/10/2026; eventos do site com teto por sessão, conta e hora (`0023`).

**Condições e limites:** O site e o Cloudflare ainda não têm limite de requisições por IP nem
Bot Fight Mode; ver o [plano geral](plano-geral.md).

#### 18. Limpeza de contas

Job remove contas após carência e dados associados, incluindo sessões anônimas elegíveis.

**Condições e limites:** Não apaga mensagens já entregues no Telegram.

#### 19. Falhas de entrega

Contagem e pausa após recusas seguidas do destinatário (bot bloqueado ou conversa inexistente);
a mensagem do dia entregue zera a contagem. O resumo de operação diz quem recusou a mensagem do
dia e quem foi pausado.

**Condições e limites:** Limiar configurável. O bloqueio só é percebido no envio seguinte, a
pausa automática não grava motivo e a retomada é pelo site.

#### 20. Agendamento

Workflow manual disparado pelo cron-job.org, às 07:23 e de novo às 07:58, ou pelo vínculo. Quem
já recebeu a mensagem do dia de Brasília fica de fora (`0036`), então o segundo disparo só atende
quem ficou sem mensagem. O vigia confere às 09:13 se o diário terminou bem e avisa o chat de
operação se não.

**Condições e limites:** Não há cron nativo no workflow diário; o vigia só lê. Mensagem entregue
sem que a marca do dia seja gravada pode chegar de novo no segundo disparo.

#### 21. Relatório CLI

Aquisição, visitas da landing por origem (`utm_source`, domínio do referrer ou direto), coorte,
participação no feedback, tempo observado até a primeira entrega e abertura, utilidade semanal e
por área do curso, contas pausadas por motivo e recusas com denominadores.

**Condições e limites:** Sessões cuja landing é de página local (caminho de arquivo ou `/web/`)
saem do relatório; contas da equipe ainda entram na coorte.

**Código de referência:** `radar/reporting/funil.py`, `radar/domain/metricas.py`,
`radar/storage/metricas.sql`.

#### 22. Testes

Python, Deno, DOM simulado e PostgreSQL isolado via PGlite.

**Código de referência:** `tests/`, testes nas Edge Functions.

---

## Comandos

A CLI (`uv run python -m radar`) tem `verificar`, `coletar`, `avaliar`, `testar-telegram`,
`testar-local`, `rodar`, `rodar --perfil`, `metricas`, `julgar`, `gabarito` e `descartes`. O que
cada um faz, os efeitos externos e os cuidados estão no
[guia de desenvolvimento](desenvolvimento.md#3-comandos).

## Configuração e manutenção

Configuração Python em `.env` e secrets do Actions; frontend usa somente URL/chave pública
Supabase e site key do Turnstile. Nunca colocar `DATABASE_URL`, senha, chave do Resend ou
`service_role` no frontend. O atendimento com trava de sessão requer conexão compatível com
sessão, como conexão direta ou session pooler; não usar transaction pooler para essa trava.

Mudanças de banco entram em novas migrations. Conferir `supabase migration list --linked`
antes/depois de aplicar: objetos existentes e histórico de migrations são coisas distintas.
Os passos concretos e as evidências remotas estão no [guia](guia-publicacao-e-piloto.md).

## O que não está incluído

- Candidatura automática ou envio de currículo. A candidatura só é registrada quando a pessoa
  a declara em "Me candidatei", na pergunta do dia seguinte.
- Painel web de métricas e lista de vagas no painel da conta.
- Pagamentos, assinatura e campanhas de marketing por e-mail.
- Login social na interface, múltiplas cidades/modalidades por perfil ou cadastro pelo diálogo do bot.
- Ajustes automáticos de pesos por todo feedback ou garantia de processamento único dos callbacks.
- Jooble ligada em produção (em 16/11 a variável `FONTES` do repositório não existe) e
  enriquecimento da descrição das vagas que ela agrega.

As métricas deduplicam respostas, mas eventos brutos podem repetir; só abertura repetida do
mesmo envio e pausa ou vínculo do mesmo perfil a menos de um dia do anterior não são gravados.
Apagamento definitivo altera a base histórica, inclusive denominadores de semanas anteriores.
Consulte [Métricas](metricas.md) antes de comparar períodos ou tratar uma abertura como utilidade.

## Estado de disponibilização

O site está em `https://radarestagio.com` desde 03/10/2026, com Turnstile ligado e os Termos e a
Política na versão `2026-10-08`. Em 22/10 o banco tinha as migrations `0001` a `0036`; em 17/10 as
duas Edge Functions estavam com o código da `main`, publicado em 08/10; o
[guia](guia-publicacao-e-piloto.md#estado-conferido) tem as conferências. Falta o
teste completo com conta da equipe (reenvio, recuperação, entrega, feedback e controles). Não
confundir testes automatizados com validação de utilidade por estudantes.
