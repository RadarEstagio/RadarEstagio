# Contrato entre o site e o radar

Atualizado até a migration `0035` em 08/10/2026, junto com `web/assets/app.js`.
O frontend usa Supabase Auth, tabelas e RPCs autorizadas. Não chama uma API Python do Radar.
A referência executável é o [app.js](../web/assets/app.js); o schema é definido pelo
[histórico de migrations](../supabase/migrations/).

## Cadastro e confirmação

O cadastro coleta o perfil antes de `signUp`. Envia em `options.data.cadastro_radar`:

| Campo | Conteúdo |
|---|---|
| `perfil` | `curso`, `periodo`, `habilidades`, `cidade`, `modalidade`, `areas_de_interesse`, `pessoa_com_deficiencia` (opcional) |
| `aceitou_termos` | `true` obrigatório |
| `aceita_emails` | Booleano independente, desmarcado por padrão |
| `versao_dos_termos` | Versão aceita em formato de data válida; manter coerente com os documentos |
| `sessao_id` | UUID da sessão de origem do funil; fica em memória na página quando o navegador bloqueia o armazenamento |

As opções de `areas_de_interesse` **dependem do curso**: o formulário lê `assets/areas.json`
(arquivo gerado a partir de `radar/domain/areas.py` por `uv run python -m scripts.gerar_areas`;
nunca editar à mão), descobre a área do curso digitado e monta
só as subáreas dela. Curso sem área conhecida esconde o campo em vez de oferecer opções de outra
formação, e o envio repete as áreas já salvas em vez de gravar lista vazia (08/10/2026). O banco
recusa qualquer valor fora do catálogo, então o site nunca deve inventar um.
A área sai de `normalizarCurso`, que espelha `normalizar_curso` com os prefixos, sufixos,
sinônimos, genéricos e abreviações do `areas.json`; `tests/fixtures/cursos_normalizados.json`
trava a paridade. Com o catálogo carregado e o curso sem área, a etapa de habilidades abre com um
aviso que não bloqueia: as vagas ficam menos precisas e vale voltar e escolher o nome na lista.

O campo de curso abre uma lista com os `cursos_sugeridos` do mesmo `areas.json`, em ordem
alfabética e filtrada sem acento conforme a digitação, com o mesmo comportamento da lista de
cidades. Ao contrário da cidade, o curso continua livre: quem não acha o seu na lista segue com o
texto digitado, e o `index.html` não guarda cópia da lista. Se o arquivo não carregar, o campo
avisa e a digitação vale.

O banco valida o payload e preserva cópia em `cadastros_pendentes`, sem acesso direto pelo
navegador. Na confirmação, cria o perfil com os dados e aceite registrados. O retorno consulta
sessão e banco, inclusive quando a confirmação ocorre em outro aparelho. Cópia que não valida mais
não trava a confirmação (`0035`): o banco a descarta, confirma o e-mail e a pessoa chega em
"Complete seu perfil", como no link reenviado.

A cópia só vale para o primeiro link. `signUp` repetido com e-mail ainda não confirmado não regrava
o cadastro nem a senha no Auth, só reenvia o link, e todo link novo (esse `signUp` ou
`auth.resend`) descarta a cópia (`0030`): quem confirma por ele chega sem perfil e completa com
`concluir_meu_cadastro`. O job diário apaga a cópia 2 dias depois do envio e a conta não confirmada
30 dias depois do último link. O cadastro não fica nos metadados nem na identidade do Auth
(`0027` e `0030`).

**Não inserir diretamente em `perfis`.** A `0014` revogou essa permissão. Para usuário
confirmado sem perfil, o frontend chama `concluir_meu_cadastro({ cadastro })`. A RPC valida o
payload e usa a identidade autenticada. Senha é enviada somente ao Auth.

O login implementado usa e-mail e senha. Reenvio usa `auth.resend`, com e-mail editável e espera
de um minuto. Recuperação usa `resetPasswordForEmail` e `updateUser` após sessão de recuperação.
O retorno utiliza `?fluxo=recuperar`; precisa estar autorizado no Auth. Quando configurado,
o token do Turnstile é passado nas operações suportadas e descartado após a tentativa.

## Perfil e limites de escrita

`perfis.id` identifica o perfil e é o argumento de `rodar --perfil`. `user_id` referencia
`auth.users.id`. O navegador autenticado acessa apenas a própria linha pelas políticas RLS.

| Campos | Responsabilidade |
|---|---|
| `id`, `user_id`, `criado_em` | Criação pelo banco; identidade não editável pelo formulário |
| `curso`, `periodo`, `habilidades`, `cidade`, `modalidade`, `areas_de_interesse`, `pessoa_com_deficiencia` | Dados validados no cadastro e editáveis pelo dono |
| `ativo` | Pausar/retomar pelo painel; sistema também pode pausar por falhas de entrega |
| `motivo_pausa` | Motivo opcional da pausa atual; fica nulo ao retomar e não é histórico |
| `aceita_emails` | Preferência reversível pelo dono |
| `atualizado_em` | Atualizado ao salvar o perfil |
| `termos_aceitos_em`, `versao_dos_termos` | Registro protegido do aceite; não atualizar diretamente |
| `telegram_chat_id`, `token_vinculo` | Vínculo gerenciado pelo webhook/RPC; somente leitura no frontend |
| `excluida_em` | Gerenciado pelas RPCs de exclusão e cancelamento |
| `entrega_imediata_disparada_em`, `entrega_imediata_atendida_em` | Controle da entrega imediata, gravado pelo webhook e pelo job; somente leitura no frontend, porque a `0021` concede `update` só às colunas editáveis |
| `ultimo_dia_atendido` | Dia de Brasília em que o job entregou a última mensagem; só o job escreve, para um segundo diário no mesmo dia não repetir a mensagem (`0036`) |
| `ativado_em` e campos operacionais | Gerenciados pelo sistema |

Há uma cidade e uma modalidade por perfil. Modalidades aceitas: `remoto`, `presencial`,
`hibrido`, `indiferente`. O catálogo de áreas está no domínio e na validação da `0014`.
Editar perfil e preferências usa `update` na própria linha, limitado por grants e RLS.

`pessoa_com_deficiencia` é `true`, `false` ou `null`. O formulário oferece Sim, Não e Prefiro não
informar, esta marcada por padrão, e manda `null` para ela; perfil anterior à pergunta também tem
`null`, com o mesmo efeito. No cadastro a chave é opcional, e qualquer tipo além de booleano e
`null` é recusado (`0026`). É dado sensível: não vai para propriedade de evento, log nem prompt, e
o texto ao lado da pergunta diz para que ela serve. Com `true`, vaga para PCD compatível vem
primeiro; com `false`, vaga exclusiva para PCD não é enviada.
Não usar `upsert` como substituto do fluxo de criação.

Tetos de texto (`0025`), iguais aos que `validar_cadastro_radar` cobra desde a `0014` e medidos no
texto cru. O site limita a digitação com o mesmo `maxlength`, e um teste lê os números da migration.

| Campo | Teto | Por que esse número |
|---|---|---|
| `curso` | 200 caracteres | Maior curso do catálogo: 37; com o maior prefixo e sufixo que a normalização conhece, 84. A folga cobre o curso digitado livre |
| `cidade` | 120 caracteres | Maior município de `cidades.json`: 36 |
| cada habilidade | 100 caracteres | Maior sugerida: 23; a folga é da habilidade digitada |
| `habilidades` | 50 itens | Limite da `0018` |
| `areas_de_interesse` | 50 itens, só do catálogo | O catálogo tem 45 subáreas; o limite barra repetição sem fim |
| JSON do cadastro | só as chaves listadas em "Cadastro e confirmação" | O cadastro pendente guardava qualquer chave extra |

Perfil antigo acima de um teto faz a `0025` falhar no `db push`, sem aplicar nada.

`habilidades` e `areas_de_interesse` são listas de **uma dimensão** (`0031`): lista de listas
passava nos checks de conteúdo, que achatam a dimensão, e derrubava a leitura dos perfis no
pipeline. Lista vazia e `areas_de_interesse` nula continuam aceitas, e perfil antigo
multidimensional faria a `0031` falhar no `db push` como um teto estourado.

`cidade` é um município do IBGE no formato `Nome, UF` (`Rio de Janeiro, RJ`), escolhido na lista
de `web/assets/cidades.json`, que sugere as cidades conforme a pessoa digita, sem exigir acento.
O site recusa texto fora da lista e grava a forma da lista quando a pessoa digita sem acento ou
sem o estado e o nome é de uma cidade só; nome repetido em mais de um estado pede a escolha na
lista. O banco aceita qualquer texto de até 120 caracteres (e de pelo menos 2 no cadastro): a lista é
regra do cadastro, não do schema, e o pipeline lê o nome e o estado para achar a região imediata. Se a lista não carregar, o
cadastro aceita o texto digitado e avisa, para uma falha de rede não custar a conta. A lista vem
de `uv run python scripts/gerar_cidades.py`, que lê os municípios e a população do Censo 2022
nas APIs do IBGE; a população só ordena as sugestões. Regerar quando o IBGE criar município.

O perfil aceita uma cidade e uma modalidade. `cidades_aceitas` e `modalidades_aceitas` existiram
sem leitor nem escritor e saíram na migration `0012` (04/09/2026); só voltam junto da tela que as
escreva, e se o piloto mostrar que alguém quer mais de uma cidade.

`habilidades` é uma lista de zero a cinquenta strings não vazias, com no máximo 100 caracteres
cada, contando os espaços nas pontas desde a `0025`. Cada item é o que a pessoa adicionou na tela,
sem separar por vírgula; habilidade composta ("Python, SQL") é partida pelo Python na comparação. Lista vazia significa que o estudante ainda não informou
habilidades; não é convertida em texto sentinela nem implica incapacidade. O caminho de publicação
compatível é: disponibilizar o Python que lê lista vazia (C02), aplicar a migration `0018`
preservando perfis e permissões, e só então liberar o frontend que oferece esse caminho (C03).

## Controles da conta

Decisões de interface preservadas da revisão de 08/09: o campo de habilidade limita a
digitação a 100 caracteres (`maxlength` e recorte em `addCustomSkill`), sem aviso de corte; a dica
do campo diz "Uma por vez, com até 100 caracteres".
A 51ª habilidade é recusada com erro no campo, digitada ou sugerida, e Continuar não sai da etapa
com a 51ª pendente; o corte de 100 é por ponto de código. O curso exige 2 caracteres na tela, como
no banco. O envio também valida o limite para listas
legadas. Foi escolhido o limite nativo para texto e erro explícito para quantidade, evitando
apagar uma seleção sem explicação. Remover a proteção do site deixaria a recusa só no banco.

Logout e troca de conta limpam interesses e dados de perfil em memória; respostas pendentes
do catálogo não podem restaurar outra sessão. Sair da conta também limpa o que a conta desenhou na
tela — resumo, habilidades, preferência de e-mails e o `href` do botão do Telegram — e devolve
`contaMostrada` a nulo (08/10/2026). Ao editar a mesma conta, seleções existentes
devem ser preservadas. Fechar o diálogo de cadastro (Esc, X, clique fora ou voltar) não limpa: o
rascunho fica na memória da página, sem armazenamento, e reabre na mesma etapa, sem senha nem e-mail
e só para a mesma dona, o usuário da sessão ou o visitante. Qualquer troca de dona limpa tudo,
inclusive login e sessão de outra aba; só o `signUp` feito do rascunho o leva para a conta nova.
Nenhum envio com o conteúdo do formulário (edição, `concluir_meu_cadastro`) sai se a sessão atual não
for a dona: o formulário é limpo e o site pede para entrar de novo. O mesmo vale para as ações da
conta: a página guarda o `user_id` da conta desenhada, lido da linha de `perfis` ou, na conta sem
perfil, da sessão, e antes de editar, pausar, retomar, salvar o motivo, mudar os e-mails, desvincular,
excluir, cancelar a exclusão, exportar ou apagar a conta sem perfil confere que a sessão atual é dessa
conta. Com outra conta na sessão nada é chamado e o site pede para entrar de novo; sem sessão, segue
como antes. Os `update` filtram pelo `user_id` da conta mostrada. Pausa é confirmada antes da pergunta opcional: falha ou omissão da
resposta não desfaz a pausa; retomar limpa o motivo.

| Operação | Caminho |
|---|---|
| Editar, pausar, retomar e revogar e-mails | `update` de colunas permitidas em `perfis` |
| Desvincular | RPC `desvincular_meu_telegram` |
| Solicitar exclusão | RPC `excluir_minha_conta` |
| Excluir conta sem perfil | RPC `apagar_minha_conta_sem_perfil` |
| Cancelar exclusão | RPC `cancelar_exclusao_da_minha_conta` |
| Exportar JSON | RPC `baixar_meus_dados` |

As RPCs operam sobre `auth.uid()`, sem receber o ID de outro usuário. Exclusão marca a conta,
solta o chat e rotaciona o token; não altera `ativo`. O painel mantém sessão para permitir
cancelamento, apresenta a data prevista e bloqueia controles incompatíveis com a exclusão.
A policy também rejeita updates de perfil marcado. Cancelar preserva a pausa anterior e
exige novo vínculo. O job executa a limpeza após a carência configurada de 60 dias.

Conta confirmada sem perfil não tem o que marcar. `apagar_minha_conta_sem_perfil()` (`0024`) apaga
na hora o usuário do Auth, com os eventos e o cadastro pendente por cascata, e os eventos anônimos
das sessões dele. Sessão dele é a que o banco atribuiu pelo `sessao_id` do cadastro, em evento com
`origem = 'banco'`, e nunca a que tem evento de outra conta (`0035`): escrever `sessao_id` em
evento de funil não dá a ninguém os eventos anônimos de outro navegador. O job usa a mesma regra
nas contas excluídas e nas não confirmadas. Recusa conta com perfil (`55000`) e chamada sem
sessão (`42501`); só
`authenticated` executa. O site a oferece sob o formulário de completar o perfil e, depois dela,
encerra a sessão local.

O motivo da pausa é opcional e aceita somente `conseguiu_estagio`, `interrompeu_busca`,
`sem_vagas_uteis`, `frequencia` ou `outro`. A coluna representa a situação atual, não registra
histórico e não é preenchida para pausas técnicas pelo sistema. O frontend limpa o motivo no
mesmo update que retoma as entregas.

## Elegibilidade acadêmica — decisão D01 em aberto

Preparado em 08/09/2026 a partir do contrato atual e dos casos pedidos em E02. O código mantém
`periodo` como inteiro maior ou igual a 1, uma área principal por curso, subáreas do catálogo e
as exceções já existentes de computação. Nenhuma equivalência nova, migration ou ajuste de peso
foi criado nesta preparação.

| Caso | Entrada atual/limitação | Opção A | Opção B | Impacto que a equipe precisa escolher |
|---|---|---|---|---|
| Curso técnico por módulo | `periodo` aceita inteiro, mas módulo não significa semestre automaticamente | preservar o número como módulo e exibir o rótulo informado | mapear módulo para uma etapa acadêmica mediante catálogo por instituição | altera cadastro, texto de comparação e compatibilidade de perfis antigos |
| Graduação por ano | o formulário chama o campo de período e não conhece duração do curso | manter ano/período como ordem declarada, sem conversão | cadastrar duração/escala da formação e converter apenas com fonte confiável | adiciona campos e regra de migração; não decidir por suposição |
| Anúncio exige curso exato | o match usa curso/área atual e pode ter informação incompleta | exigir correspondência exata quando o anúncio declarar isso | aceitar correlatos definidos por catálogo revisado | altera ranking e elegibilidade; precisa de exemplos públicos |
| Anúncio aceita correlatos | não há contrato geral de equivalência entre formações | tratar correlato como desconhecido até ser declarado | manter catálogo de correlatos com versão e responsável | afeta perfis antigos, avaliação e explicação da recomendação |
| Interesse em atividade de outra área | interesses dependem da área do curso no frontend | permitir interesse declarado, sem transformar em formação elegível | criar subárea transversal com regra explícita | afeta catálogo e comparação, mas não deve falsificar curso |
| Curso/alias ausente | curso desconhecido não recebe sugestões de outra área | preservar curso livre e registrar desconhecido | aprovar alias em catálogo versionado antes de classificar | exige revisão de domínio; não deve apagar seleção do usuário |
| Profissão fora das áreas atuais | catálogo não cobre todos os cursos e profissões | grupo “Não classificado” até evidência suficiente | adicionar área/subáreas após caso observado e revisão | migration, frontend e pontuação separados; não ampliar agora |
| Frequência, pesos e fontes | decisões não são consequência automática do curso | manter contrato vigente e abrir tarefa específica | mudar somente após caso medido e decisão registrada | não misturar com equivalência acadêmica |

### Decisões solicitadas

1. Para técnico e graduação, qual escala deve ser armazenada e mostrada sem converter módulo,
   ano ou semestre por inferência?
2. Em que condições um anúncio declarado como “correlato” pode aceitar outro curso, e quem
   mantém esse catálogo?
3. O grupo “Não classificado” é suficiente enquanto aliases e novas profissões não tiverem
   casos reais? A resposta deve incluir os exemplos de E02.
4. Quais termos de uma fonte podem ser guardados como alias e qual será a versão do catálogo?

Até a decisão, o frontend deve manter o contrato executável atual: período inteiro, curso
declarado, área do catálogo quando reconhecida e desconhecido sem equivalência inventada.
Implementação posterior deve ser dividida em contrato/migration, leitura e avaliação Python,
interface e verificação integrada, com compatibilidade explícita para perfis existentes.

## Telegram e entrega

O botão abre `https://t.me/RadarEstagio_bot?start=<token_vinculo>`. O usuário confirma Start;
o webhook recebe `/start`, valida o token e grava o chat. O token é rotacionado no vínculo.
O site deve reler o perfil ao retornar, sem reutilizar token antigo.

O vínculo dispara `workflow_dispatch` para esse perfil, exceto entre 06:23 e 07:23 de Brasília,
quando aguarda o diário. Sem configuração de dispatch, o vínculo funciona e a busca fica para
o diário. Estar vinculado não garante que haverá vaga compatível naquela execução.

Feedback e abertura são tratados pelas Edge Functions. O site não escreve eventos de Telegram
em nome do usuário. Tokens de recomendações sem registro em `envios`, incluindo `testar-local`,
não permitem feedback. As regras estão no [catálogo](funcionalidades.md) e em
[Métricas](metricas.md).

## Segurança e eventos

Somente URL do projeto, chave pública Supabase e site key do Turnstile ficam no frontend.
Nunca expor senha do banco, `DATABASE_URL`, `service_role` ou secrets de Telegram/Resend.
Eventos do navegador respeitam o catálogo web autorizado; eventos de confirmação, vínculo e
primeira entrega têm fontes próprias no banco. A sessão de origem não substitui autenticação.
O site corta cada texto das propriedades em 40 caracteres, para caber nos 256 bytes que o banco
aceita em evento web (`0023`).

A `landing_visualizada` leva `pagina` (20 caracteres), `host` (30) e, quando existem,
`referrer_dominio` (36), `utm_source` (20), `utm_medium` (16) e `utm_campaign` (20) (`0032`); o
banco recusa qualquer outra chave nesse evento. Desde a `0034` (08/10/2026) o banco também cobra
o formato da `pagina`, que era a única da lista sem regra: texto que comece por `/`, com no
máximo 20 caracteres, em `[A-Za-z0-9._:/-]`. É o `pathname` do navegador cortado em 20, então
maiúscula e `:` passam e o corte do `app.js` deixou de ser a única barreira; mudar o corte ou
deixar de cortar exige mudar a migration junto. `propriedadesDaVisita` só envia o hostname do
`document.referrer`, sem `www`, sem o do próprio site (com ou sem `www` nos dois lados) e nunca
com caminho ou query, e normaliza os rótulos (minúsculas, `[a-z0-9._-]`): o check recusa a
visita inteira se um rótulo fugir disso, então
mudar a normalização exige mudar a migration e `tests/web/origem_da_visita_test.ts` juntos. A
função não lê nem grava armazenamento. Detalhe e leitura no [relatório](metricas.md).

Os cabeçalhos de resposta do site vivem em `web/_headers` e são decisão de publicação: o que cada
um protege, o que ficou de fora e como conferir depois do deploy estão no
[guia](guia-publicacao-e-piloto.md), seção 4.

Não alterar schema pelo painel nem ampliar grants para contornar um erro do frontend.
Use novas migrations e os testes de `tests/web/` para mudanças nesse contrato.

## Decisões de cadastro e privacidade

- **Cadastro no site, não no bot.** O cadastro conversacional pelo bot foi substituído por um
  site com conta: dados de perfil são estruturados (lista de habilidades, período, modalidade) e
  um formulário é mais claro que uma conversa; o bot continua sem estado e sem máquina de
  conversa; o Supabase já resolve conta (Auth) e banco de uma vez.
- **A conta fica por último no formulário**: pedir e-mail e senha antes de qualquer valor
  entregue cobra o preço antes de mostrar o produto. `signup` só é chamado no envio do último
  passo, nunca ao avançar entre etapas, e login e edição continuam com seus próprios passos.
- A confirmação de e-mail mantém um canal verificado para acesso e recuperação. O reenvio
  permite corrigir o endereço e respeita o intervalo entre tentativas.
- Aceite dos termos e autorização opcional de e-mails são controles separados. A autorização
  opcional pode ser revogada e não representa consentimento geral para todas as finalidades.
- Pausa usa `ativo`; exclusão usa `excluida_em`. Pausar não inicia apagamento nem bloqueia
  a navegação das vagas antigas, embora interrompa novos registros de interação.
- A exclusão interrompe entregas, libera o vínculo do Telegram e permite arrependimento
  durante 60 dias. Cancelar exige vincular o Telegram novamente. O atendimento de pedidos
  de eliminação imediata precisa ser definido pelos responsáveis no guia de publicação.
- Não há limpeza automática de contas abandonadas. A limpeza de sessão anônima deve atingir
  somente dados sem proprietário, preservando outras contas do mesmo navegador. Desde a `0035`
  a sessão vem do que o banco atribuiu à conta, não do que o navegador gravou no evento, e
  navegador com duas contas fica com os eventos sem dono.

## Decisões e pós-mortems do site

Movidos do `CLAUDE.md` em 20/09/2026, sem reescrita: cada um guarda a data da decisão, o que
foi medido e o limite aceito.

### Conta no site: volta à aba e botão de pausa (13/09/2026)

Voltar à aba (`focus`) só consulta
o banco com a tela de ativação à mostra e o link do Telegram visível
(`aguardandoVinculoDoTelegram`), e a condição é conferida de novo quando a consulta termina, com
sucesso ou erro. Antes, depois da ativação, toda volta à aba redesenhava a conta: descartava a
edição em andamento, sumia com a pergunta do motivo da pausa e escondia a confirmação sem
fechá-la. Um `<dialog>` aberto com `showModal` e escondido continua modal e trava a página, e no
celular não há Esc; por isso esconder a conta é sempre `esconderConta()`, que passa por
`fecharConfirmacao`, nunca `hidden = true`. O botão de pausa guarda a ação que mostrou
(`data-acao`), e o update leva `.eq("ativo", ...)` e devolve a linha (`select(COLUNAS_DO_PERFIL)`),
que desenha a conta sem leitura extra. Zero linhas significa que a conta mudou em outro lugar
(outro aparelho, pausa automática, exclusão): nada é invertido, o perfil é relido e a pessoa é
avisada. Antes, "Pausar entregas" com a conta já pausada retomava as entregas e apagava o
motivo. O JSDOM não implementa `showModal`: os testes o simulam e conferem `open`, `hidden` e se
`close()` foi chamado. O card de preços fala só da Adzuna, e
`test_card_de_precos_nao_promete_duas_fontes_de_vagas` impede que "duas fontes" volte.

### Armazenamento bloqueado e conta que não carrega (13/09/2026)

Com o armazenamento bloqueado
(modo privado, bloqueador), `eventSessionId` e `clearPendingProfile` lançavam exceção e o `signUp`
nunca era chamado. Toda leitura e escrita de `localStorage`/`sessionStorage` do site fica em `try`,
e a sessão de eventos vira um UUID em memória na página, o mesmo no cadastro e nos eventos. O
cliente do Supabase não precisa de armazenamento: o auth-js testa o `localStorage` com `try` e, se
falha, guarda a sessão em memória (conferido no código do 2.112.4 e do 2.114.0, iguais nesse
ponto; o 2.116.0 não pôde ser baixado). Custo aceito: a sessão some ao recarregar, o tema não é
lembrado e `landing_visualizada` conta toda carga. Falha ao ler sessão ou perfil deixou de virar
"Sua conta foi criada, mas o perfil ainda não foi salvo", que quem tinha perfil via com a sessão
velha ou sem rede: agora abre o login com "Não conseguimos carregar sua conta", e o aviso de perfil
pendente só sai quando o perfil foi lido e não existe (`contaSemPerfil`). A visita comum à landing
não lê mais o perfil, que era descartado. O erro de "Minha conta" na ativação vai para
`#success-message`, porque o formulário fica escondido nessa tela.

### Segunda auditoria da conta (13/09/2026)

Propriedades de evento cabem em 256 bytes: a `0023`
(branch `fix/eventos-e-reserva`) recusa evento web acima disso, e `landing_visualizada` levava o
caminho inteiro da URL. `propriedadesDoEvento` corta cada texto em 40 pontos de código, porque o
pior caractere escapado no JSON tem 6 bytes (40 × 6 mais `{"pagina": ""}` dá 254); o corte é por
ponto de código para não partir emoji, que o `jsonb` recusaria. Evento novo com dois textos exige
refazer a conta, e o teste com URL de 1.000 caracteres confere todos os `registerEvent`.
`closeSignup` fecha a confirmação antes de sair da conta, porque voltar no histórico deixava o
`<dialog>` modal aberto. Envio do perfil e exclusão sem perfil se travam até a resposta, senão a
exclusão ganhava a corrida e o erro do envio ia para o formulário escondido. A exclusão sem perfil
tem mensagens próprias (`55000`, `42501`, rede), não as do cadastro.

### Perfil, habilidades e rascunho (13/09/2026)

Os textos que o navegador grava no perfil têm teto
no banco (`0025`): curso 200, cidade 120, habilidade 100 e listas de 50 itens. São os tetos que
`validar_cadastro_radar` já cobrava desde a `0014`, agora também no `update` direto e sobre o texto
cru (espaços nas pontas furavam o `btrim`); mantê-los evita que um cadastro pendente, validado antes,
falhe na confirmação do e-mail. A folga vem dos catálogos: o maior curso sugerido tem 37 caracteres,
84 com o maior prefixo e sufixo que a normalização conhece, e a maior cidade do IBGE tem 36. O site
limita a digitação com o mesmo `maxlength` e cobra na etapa o mínimo de 2 no curso, porque o
navegador só marca texto curto que a pessoa digitou. O teste de coerência compara com o site os
checks, os dois números de cada texto em `validar_cadastro_radar` e o limite das listas da `0018`, e
exige que perfil e cadastro aceitem todas as subáreas de um curso; lendo só os checks, mudar a
validação do cadastro passava. Habilidade digitada nunca é separada por vírgula: cada item na tela é
um item no banco. O envio partia o campo oculto por vírgula, então "Pacote Office (Word, Excel)"
virava dois pedaços e 50 itens na tela viravam mais de 50 no banco, que recusava. Separar ao adicionar
exigiria copiar no site as regras com que o Python já parte a habilidade composta (parênteses, " e ",
nível da última parte). O corte de 100 é por ponto de código, como em `propriedadesDoEvento`: o
`slice` partia emoji e o Postgres recusava o JSON. O limite de 50 vale também para a sugerida e para
Continuar, que antes passavam sem aviso. Fechar o diálogo (Esc, X, clique fora, voltar) não apaga o
rascunho: ele fica na memória da página, sem armazenamento, e reabre na mesma etapa, mas sem senha nem
e-mail e só para a mesma dona. Senha e e-mail saem porque identificam a pessoa, e quem reabre já
refaz a etapa da conta por causa da senha. O rascunho guarda a dona (`donoDoRascunho`): o id do
usuário da sessão, ou visitante. Qualquer troca de dona limpa tudo: ao reabrir, na volta do link, ao
completar o perfil, ao ler a conta e depois de um login. Só o `signUp` feito do rascunho o adota,
porque é a mesma pessoa se cadastrando; se ele espera a confirmação do e-mail, a sessão que chega com
esse e-mail também o mantém (`emailDoCadastroEnviado`). Login pelo diálogo e sessão vinda de outra aba
nunca adotam. Sessão que falha ao renovar limpa o rascunho de conta, porque não se sabe quem é a dona.
E nada do formulário é gravado numa conta que não é a dona: antes da edição, do `concluir_meu_cadastro`
e da troca de conta, a sessão atual precisa ser a dona, senão o formulário é limpo e aparece "Sua
sessão mudou". Em duas abas, a edição de A aberta aqui era gravada na conta de B que entrou na outra;
o `main` faz o mesmo. Logout, exclusão e o "Entrar" do cabeçalho seguem limpando. Custo aceito: na
mesma aba, quem abre o cadastro depois de um visitante vê o curso, a cidade e as habilidades dele até
entrar numa conta; depois do envio, reabrir mostra o que foi enviado.

### Navegação da conta no celular (16/09/2026)

A conta mostra um painel por vez
(`mostrarSecaoDaConta`), e os links de `.account-nav` são o único caminho para Entregas, Dados e
acesso e Privacidade. A regra que escondia a navegação até 860px vinha de quando as seções apareciam
juntas; depois da troca para um painel por vez, no celular não havia como pausar, sair, baixar os
dados, desvincular o Telegram ou excluir a conta. Agora ela é uma barra horizontal abaixo da marca,
de borda a borda e com rolagem própria, dentro do cabeçalho grudado, que cresce uma linha de 44px.
A barra lateral vira grade para a barra ocupar a linha inteira, e a navegação leva
`contain: inline-size`: sem isso a largura dos links entra no cálculo das colunas da marca e do
"Voltar ao site" e pode quebrar o botão em duas linhas. O JSDOM não avalia media query, então
`test_navegacao_da_conta_segue_visivel_no_celular_com_as_quatro_secoes` lê o CSS e recusa regra de
tela estreita que esconda a navegação ou os links. Limite aceito: quem abre a conta direto numa
seção pelo endereço (`#account-privacy-panel`) pode ver o item ativo cortado na borda direita até
rolar a barra; o título da página já diz a seção.

### Ações da conta conferem a conta mostrada (16/09/2026)

As ações de "Minha conta" usavam a sessão
atual, e o auth-js relê a sessão do armazenamento a cada `getSession`. Com a conta de A na tela e B
entrando em outra aba, Excluir marcava B e soltava o Telegram dele, Desvincular soltava o de B, pausa,
motivo e e-mails gravavam na linha de B, Cancelar exclusão e Baixar meus dados agiam sobre B, e a conta
sem perfil de A apagava B na hora. A página guarda o id da conta desenhada (`contaMostrada`):
`showAccount` o lê da própria linha, e por isso `COLUNAS_DO_PERFIL` traz `user_id`; a conta sem perfil o
lê da sessão que a abriu. Toda ação da conta que chama o Supabase (editar, pausar e retomar, motivo,
e-mails, desvincular, excluir, cancelar a exclusão, baixar os dados e apagar a conta sem perfil) passa
antes por `recusarSeASessaoMudou`: com outra conta na sessão nada é chamado e `recusarPorTrocaDeSessao`
leva ao login com "Sua sessão mudou". É a mesma saída do rascunho de outra dona, que passou a usar
`abrirLogin` e por isso esconde a conta, a confirmação e o "Excluir minha conta" da conta sem perfil.
Sessão ausente segue como antes. Os `update` filtram por `contaMostrada`, não pelo id lido da sessão, e
uma troca entre a conferência e a requisição não grava em B, porque o RLS não deixa o token de B
alcançar a linha de A. As RPCs agem sobre `auth.uid()` e não têm esse fecho: a janela é a de uma
leitura de sessão. Ficam de fora de propósito o "Minha conta" da ativação e a volta à aba, que releem e
desenham a conta da sessão atual, e "Sair da conta", que encerra a sessão que estiver no navegador
(o `signOut` global também revoga as outras sessões dessa conta). Controle novo da conta que chame o
Supabase precisa da conferência, e teste que clica num controle da conta precisa desenhá-la antes
(`?conta`), senão a ação é recusada.

### Termos e Privacidade seguem o tema do site (04/10/2026)

As páginas `termos.html` e `privacidade.html` eram sempre escuras, com tokens próprios, e destoavam
da landing no tema claro. Agora usam os tokens do site (`--paper`, `--surface`, `--ink`, `--muted`,
`--line`, `--accent-text`) e o mesmo script de `index.html`, que lê `prefers-color-scheme` e grava
`data-tema` na raiz antes de pintar. Desde 07/10/2026 esse script lê o tema guardado (ver abaixo),
então os Termos abrem no tema escolhido na landing.

### Hero lado a lado e faixa de áreas (07/10/2026)

Na tela larga, o hero empilhado deixava o chat abaixo da dobra. A partir de 981 px, título e chat
dividem a tela, e a animação da mensagem começa ao carregar, porque o chat já aparece sem rolar;
abaixo disso o hero continua empilhado e a animação segue esperando 90 px de rolagem. O hero ocupa a
altura da janela menos o cabeçalho e o espaço da frase da faixa, de modo que só a frase fique acima
da dobra e os ícones apareçam ao rolar. Em janela com menos de ~775 px de altura útil, o chat não cabe junto da frase.

A faixa "Fontes e tecnologias do Radar" (Adzuna, Gemini, Telegram) saiu: falava com quem constrói o
produto, e a atribuição da Adzuna já está em cada vaga do chat e na FAQ. No lugar, uma fila de
ícones das áreas do catálogo, sem nome visível; o nome aparece ao passar o mouse ou focar pelo
teclado, e só a passagem sobre um ícone pausa a fila. Não há logos de empresas: sem parceria, logo
daria a entender uma que não existe. A frase diz "todas estas áreas", não "todas as áreas", porque
cursos como Medicina não caem em nenhuma.

Os ícones dessa fila são ilustrações 3D (14/10/2026), uma por área, em
`web/assets/areas/<área>.webp`: WebP com transparência, 144 × 144 px, até 12 KB, com `<img alt="">`
porque o nome já está no botão. O tile destaca com a borda de acento e uma ampliação leve, e não
mais com o fundo de acento sólido, que engolia a ilustração. O gerador é
`scripts/gerar_icones_das_areas.py`: recebe uma pasta com `<área>.jpg|png|webp`, tira o fundo
branco, recorta, centraliza com margem fixa e exporta; roda com
`uv run --with pillow python scripts/gerar_icones_das_areas.py <pasta>`, e as imagens originais
não são versionadas. O primeiro set saiu azul e foi trocado em 15/10/2026 por um verde, gerado com
`limited palette of muted forest green, white and one warm accent` no prompt: recolorir por matiz
deixou manchas nas partes brancas. Trocar a cor de novo é regerar as imagens e rodar o script,
sem mexer em HTML nem CSS. No tema escuro o verde do objeto tem menos contraste com o tile do que
tinha o azul; se incomodar, o ajuste é o fundo do tile, não as imagens.

As vagas do chat de exemplo levam a atribuição em texto, "Jobs by Adzuna" com os dois links, como
a mensagem real do Telegram (`ATRIBUICAO_DA_ADZUNA`), e não o selo com o logo (09/10/2026): o logo
de 23 px no meio de um balão de 11 px quebrava a leitura e mostrava algo que o Telegram nunca envia.
O selo fica na resposta da FAQ sobre a origem das vagas.

As áreas ficam no HTML, e não montadas a partir do `areas.json`, para a landing não baixar o
catálogo ao abrir: carregá-lo cedo mudava o cadastro, que conta com o catálogo ser buscado só ao
abrir o formulário. `test_a_faixa_da_landing_mostra_exatamente_as_areas_do_catalogo` prende a lista
a `domain/areas.py`; área nova no catálogo exige o ícone na faixa. O JavaScript repete a lista até
cada metade da fila passar da largura de qualquer tela, com as cópias fora do leitor de tela e do
Tab; com duas cópias só, a fila acabava antes da borda direita.

A fila anda por JavaScript, a 16 px por segundo, e não por `@keyframes` (08/10/2026). Com a animação em CSS, a pausa
dependia de `:hover`, que cada navegador atualiza de um jeito: no Safari, um ícone que chegava sob o
cursor parado travava a fila sozinho; no Chrome, ele passava sem parar e a fila parava de repente no
movimento seguinte; nos dois, a parada era seca. O loop em `requestAnimationFrame` só considera o
ícone apontado quando o mouse se mexe (`pointermove`), desacelera e acelera em vez de parar seco e
para também com o foco do teclado. Os testes do site guardam os quadros do `requestAnimationFrame` e
os rodam com `passarQuadros`.

Clicar numa área abre o cadastro com a lista de cursos restrita aos `cursos_sugeridos` dela. Não
preenche um curso, porque quase toda área tem vários; área de um curso só (Direito) já vem
preenchida. Rascunho com curso não é sobrescrito, digitar volta a buscar em todos os cursos e as
outras chamadas de cadastro limpam a restrição. O clique registra `cta_cadastro_aberto` com origem
`faixa_de_areas`.

### Tema claro por padrão e escolha lembrada (07/10/2026)

Desde 16/09 o site seguia o tema do sistema a cada abertura e não guardava o botão, para uma
escolha antiga não passar por cima do sistema. O efeito era o F5 desfazer a escolha: com o sistema
no escuro, trocar para o claro e recarregar voltava ao escuro. Agora o site começa sempre no claro,
que rende mais leitura para quem tem visão normal (resumo da Nielsen Norman Group), e o botão grava
`radar-tema` no `localStorage`. O script do `head` da landing, dos Termos e da Privacidade lê a
chave antes da primeira pintura, então a escolha vale ao recarregar, entre páginas e em visitas
futuras. Com o armazenamento bloqueado, o site fica no claro e o botão vale só durante a visita.
A chave tem o mesmo nome da usada até 16/09, então quem escolheu o escuro antes volta a vê-lo.
A Política diz que a escolha fica no navegador.

### Perda de dado na conta, foco e queda do CDN (08/10/2026)

Quatro achados médios da auditoria de 07/10/2026, todos em `web/assets/app.js`.

**Curso fora do catálogo não apaga as áreas salvas.** `areasDeInteresseDoFormulario` devolvia lista
vazia quando `areaDoCurso` não reconhecia o curso: quem editava o perfil e trocava o curso por um
nome que o catálogo não conhece via o campo de áreas sumir da tela e o `update` gravar lista vazia,
sem aviso. Agora esse caminho repete as áreas salvas, como o caminho sem catálogo carregado já
fazia, e a linha "curso/alias ausente … não deve apagar seleção do usuário" da tabela de
elegibilidade passa a valer nos dois. Trocar por outra área reconhecida continua descartando as
subáreas que a área nova não oferece. Limite aceito: quem desmarcou uma subárea e só depois trocou
o curso por um desconhecido volta a gravar a lista salva, não a desmarcação; o banco aceita, porque
valida cada valor contra o catálogo inteiro e não contra a área do curso.

**Avançar para as habilidades não joga o foco no `<body>`.** `showStep` foca o primeiro controle da
etapa, e a continuação assíncrona de `montarHabilidadesDoCurso()` trocava os filhos do
`#skill-picker` logo depois, destruindo o elemento focado: quem usa teclado ou leitor de tela
voltava ao topo do documento a cada avanço. Agora o foco que estava dentro do picker volta para a
primeira sugestão nova, ou para o campo de habilidade digitada quando o curso não tem sugestões. As
outras etapas não precisam disso porque não trocam o conteúdo depois do `showStep`.

**Sair da conta apaga o que a conta desenhou.** O handler escondia os painéis e deixava no DOM o
resumo do perfil, as habilidades, a preferência de e-mails e, no `href` do `#telegram-link`, o
`token_vinculo` de quem ainda não tinha vinculado. O token é de uso único, então em navegador
compartilhado quem o lesse no fonte ligaria o próprio Telegram àquela conta. `esquecerContaMostrada()`
limpa os quatro e devolve `contaMostrada` a nulo. A limpeza fica no handler de sair e não em
`esconderConta()` porque `prepareMissingProfile` grava o `contaMostrada` antes de chamar
`resetDialogView()`, e limpar ali tiraria a conferência de sessão da conta sem perfil.

**Falha de carregamento deixou de virar erro de configuração.** O `supabase-js` vem do jsDelivr, e
`getClient` tratava biblioteca ausente e configuração ausente na mesma mensagem, que manda informar
a chave pública em `web/config.js` — um arquivo que está certo e que o estudante não tem como
editar. A biblioteca ausente ganhou mensagem própria, que pede recarregar a página e trocar de rede
ou desligar o bloqueador, e a mensagem de configuração voltou a valer só para a configuração.
Medimos a alternativa de servir o arquivo do próprio domínio, que o Workers já faria: são 218.610
bytes (54 KiB em gzip) sobre os 364 KiB do `web/`, a versão passaria a subir à mão com o arquivo
baixado e conferido no lugar da linha única do `index.html` que
`test_cliente_supabase_tem_versao_fixa` prende, e a troca de origem do script mexeria no que os
cabeçalhos de segurança do `web/_headers` definem. Por isso ficou o CDN.
Limite aceito: sem o CDN o cadastro e o login continuam impossíveis; o que muda é a mensagem dizer
o que a pessoa pode fazer.

### Cada grupo de opção do cadastro anuncia a própria pergunta (08/10/2026)

"Modalidade preferida" e "Áreas de interesse" tinham o rótulo num `<span>` solto, sem `fieldset`,
sem `legend` e sem `role` com `aria-labelledby`. O grupo mais próximo de cada opção era o
`<fieldset>` da etapa, então o leitor de tela anunciava "Onde as vagas devem chegar?" e a pessoa
ouvia "Remoto, botão de opção, 1 de 4" sem nunca ouvir a pergunta. Os dois passaram a usar o padrão
que o `#campo-pcd` já tinha: o `<span>` do rótulo ganhou `id` e o `.option-grid` ganhou
`aria-labelledby` apontando para ele, com `role="radiogroup"` nos rádios da modalidade e
`role="group"` nas caixas das áreas, que não são rádios. O `<small>` das áreas ficou fora do nome e
sem `aria-describedby`: ele explica a consequência da escolha, não a pergunta. O teste calcula o
nome acessível a partir do grupo mais próximo da opção, de modo que o rótulo da etapa não passe por
nome do grupo; grupo de opção novo no cadastro precisa de `role` e rótulo próprios.

### Os endereços que o navegador contata ao abrir uma página (08/10/2026)

A Política nomeava Supabase, Telegram, Resend, GitHub Actions, Adzuna e Cloudflare, e o Google
só como Gemini, mas toda abertura de página manda endereço IP e informações do navegador para
quatro endereços que o texto não citava: `fonts.googleapis.com` e `fonts.gstatic.com`, pelo
`<link>` de fontes que a landing, os Termos e a Privacidade carregam; `cdn.jsdelivr.net`, pelo
`<script>` da biblioteca do Supabase, só na landing; e `challenges.cloudflare.com`, pelo script
que o `setupCaptcha()` injeta em cada carregamento da landing, não apenas ao abrir o cadastro.
Como isso acontece antes de existir conta e também nas próprias páginas legais, a seção 4 da
Política passou a nomear cada endereço, e o jsDelivr entrou na lista de infraestrutura fora do
Brasil. O carregamento continua igual: mudou só o que o texto declara. Servir as fontes e a
biblioteca do próprio domínio tiraria esses três endereços do caminho, e fica para quando houver
motivo além da privacidade, porque hoje o site é publicado sem passo de build.

Dois testes de `tests/test_product_copy.py` seguram o que a auditoria de 07/10 encontrou.
`test_politica_nomeia_todo_host_que_o_site_contata_ao_carregar` junta os hosts dos `<link>`,
`<script>`, `<img>` e `<iframe>` das três páginas e das atribuições de `src`, de URL e das
chamadas de `fetch` do `app.js` e do `config.js`, e exige o nome de cada um nos dois arquivos da
Política: host novo no site quebra o teste até alguém decidir como declará-lo.
`test_paginas_legais_repetem_frase_a_frase_o_proprio_markdown` compara os parágrafos do HTML com
os do Markdown frase a frase, nos Termos e na Política, porque entre 04/10 e 07/10 o HTML da
Política teve uma frase a mais que o Markdown. A comparação cobre só os parágrafos: os rótulos
dos itens divergem de propósito, porque no HTML eles são título e no Markdown abrem a frase.

### As seções do meio mostram em vez de numerar (10/10/2026)

O bloco quase preto que juntava benefícios e passos pesava a leitura, e os cartões "01, 02, 03"
repetiam a mesma estrutura três vezes sem mostrar o produto. Agora cada seção tem um formato próprio:
"Por que usar o Radar" compara procurar sozinho com usar o Radar; "Como funciona" segue uma jornada
marcada por quando cada coisa acontece ("Uma vez só", "Todo dia, sozinho", "De manhã, no celular"),
com miniaturas do perfil, de um radar varrendo e da notificação.

Em 19/10/2026 o título de "Como funciona" passou de "Você preenche uma vez. O Radar procura todo
dia." para "Do manual ao automático em um cadastro.", porque a fórmula "Você faz X. O Radar faz Y."
se repetia no cartão final. O título do cartão final ficou como estava.

Em 15/10/2026 saiu a terceira seção, "Antes de chegar até você", que peneirava seis vagas
ilustrativas para um perfil de exemplo. Ela repetia a mensagem das outras duas (só chega vaga
compatível), e a lista com um selo por destino pedia leitura atenta na primeira olhada. O que só ela
dizia foi para dois lugares: o aviso do que conferir virou item do cartão "Com o Radar", e o que fica
de fora (outra área, anos de experiência, distância e vaga repetida) foi para a resposta do FAQ
sobre como o Radar decide. Cada caso citado ali corresponde a uma regra que o motor aplica
(`fora_da_area_do_curso`, `exige_anos_de_experiencia`, `localizacao_incompativel` e o histórico);
caso novo só entra no texto se houver regra por trás.

A animação de entrada depende do script. O HTML chega com `data-revelar` vazio, e só o `app.js`
o troca por `aguardando`, quando há `IntersectionObserver` e a pessoa não pediu movimento reduzido;
o CSS só esconde sob `[data-revelar="aguardando"]`. Se o script não carregar, tudo aparece pronto.

### Acessibilidade do cadastro e da faixa de áreas (14/10/2026)

Revisão feita só pelo código, sem navegador nem leitor de tela, e as correções seguem a mesma
limitação. O que ficou valendo:

- **A faixa de áreas não ganhou botão de pausar.** No toque não existe hover, então o nome do ícone
  nunca aparecia. O primeiro toque aponta a área e para a faixa, o segundo abre o cadastro, e tocar
  fora solta. `pointerType === "touch"` não limpa a área no `pointerleave`, que o toque dispara ao
  levantar o dedo. Com movimento reduzido a faixa quebra em linhas e o nome também aparece.
- **Alto contraste.** O sistema apaga fundo e sombra, então opção marcada, habilidade escolhida,
  seção ativa da conta e sugestão destacada usam `Highlight` e `HighlightText` no último
  `@media (forced-colors: active)` do CSS, que precisa ficar depois das regras que sobrescreve.
- **O carregamento do botão gira mesmo com movimento reduzido**: é feedback de estado, não
  decoração.
- **Alvo de toque de 44px** em fechar, chips de habilidade e botões de ajuda do acesso, com
  `touch-action: manipulation` nos controles. Os botões de mostrar senha e cursos ficaram em 40px
  porque cabem dentro do campo de 49px.
- **Aviso do catálogo é região que já existe**: os quatro avisos (`#courses-catalog-notice`,
  `#cities-catalog-notice`, `#skills-catalog-notice` e `#curso-nao-reconhecido`) ficam no DOM sem
  `hidden`, vazios, e o texto entra depois. Aviso novo segue o mesmo padrão.
- **A lista de cursos e a de cidades anunciam a quantidade** em `#contagem-de-cursos` e
  `#contagem-de-cidades`, que usam `.sr-only` e limpam ao fechar.
- **A dica de curso, cidade e habilidade é `aria-describedby` do campo**, e o erro do campo soma à
  dica em vez de trocá-la (`descricaoOriginalDoCampoComErro`).
- **Trocar de seção na conta leva o foco ao `#account-title`**, só por ação da pessoa; a carga
  inicial não rouba o foco.
- **Link com `target="_blank"` avisa no nome**: `aria-label` com "(abre em outra aba)" nos da Adzuna
  e do Telegram, e texto visível nos de privacidade e termos. `test_acabamento_da_interface.py`
  cobra a regra para todo link novo.
- **O campo de período usa `min-height`**, para crescer com o tamanho da letra do sistema.

Não mudaram: os pares de cor claros de propósito (exemplo dentro dos campos, avisos discretos), que
ficaram assim por decisão de design e seguem abaixo de 4,5:1.

### Pincelada na parte verde do título principal (19/10/2026).

As duas partes dos títulos tinham o mesmo peso (600), e o preto tem cerca de quatro vezes o
contraste do verde sobre o fundo claro (15:1 contra 4:1). Por isso o olho lia a parte verde como a
secundária. Entre oito formas de sublinhar comparadas lado a lado, ficou a pincelada: um traço SVG
mais grosso no meio, que sobe para a direita, sob a segunda linha do `h1`, com o verde em peso
700. O sublinhado reto foi descartado porque parece link. Testada nos títulos das seções, a
pincelada não agradou, então eles continuam só em verde.

O traço é a variável `--pincelada`, com uma versão para cada tema. Quando a frase quebra, o traço é
um só, cortado na quebra (`box-decoration-break: slice`): a segunda linha continua de onde a
primeira parou. Com `clone`, cada linha ganhava uma pincelada inteira, que afinava no fim da
primeira e no começo da segunda, e o Igor pediu a continuidade. Por isso a `.hero-title-secondary`
deixou de ser bloco, e quem quebra a linha é a `.hero-title-primary`. O espaço inseparável em
"até&nbsp;você" mantém as duas palavras juntas.

### Um só cartão de plano, sob título centralizado (19/10/2026).

Os dois planos dividiam um bloco da largura da seção, com uma linha entre cada item, e a leitura
ficava espalhada. Agora o plano é um cartão de até 420px, centrado sob o título também centralizado.
O selo fica sobre a borda de cima, o preço vem depois da descrição, a lista não tem divisórias e o
botão ocupa a largura do cartão.

Enquanto só existe o piloto gratuito, o cartão "Depois do piloto, A definir" saiu (RCD-15): ele
levantava a dúvida sobre cobrança sem oferecer nada. O compromisso que ele trazia virou a nota sob
o botão do Piloto, que repete o que os Termos dizem: sem cartão, e as condições de um eventual plano
pago aparecem antes da contratação. A ideia de um plano semanal e um mensal espera preço e oferta
(E05). Quando houver plano pago, ele volta como segundo cartão no mesmo formato.

O cartão lista seis itens, sem rótulos de grupo. Com quatro ele ficava curto. Com dez, em três
grupos (Busca, No Telegram e Sua conta), ficava alto demais, e deitá-lo em colunas na tela larga não
agradou. Saíram a primeira busca no vínculo, a cidade e a modalidade, o link da vaga original e
baixar os dados: tudo continua no produto, mas não precisa estar no cartão.

O botão do cartão continua verde e na largura toda, mas com 40px de altura e cantos de 14px
(`--radius-md`), porque a pílula de 48px pesava demais dentro do cartão. Os outros botões de
cadastro da página seguem em pílula. Com 40px, o botão fica abaixo do alvo de toque de 44px adotado
em 14/10. Foi aceito porque ele ocupa a largura inteira do cartão.

Na landing, "piloto" virou "fase de testes", porque nem todo estudante entende a palavra, e o plano
se chama Gratuito. Os Termos ainda dizem "piloto": trocar exige versão nova dos textos legais.

### Cabeçalho do celular numa linha, com menu (11/11/2026)

Até 580px, o cabeçalho grudado tinha a marca, o tema, o "Entrar" e, numa segunda linha, o botão de
cadastro da largura da tela. Eram cerca de 120px fixos, um quinto da altura de um celular de 667px,
com o conteúdo passando por baixo durante a rolagem. Com a pessoa logada, o botão virava "Minha
conta" logo acima do "Minha conta" do hero. E as seções (Como funciona, Preços, FAQ, Sobre) não
apareciam: a `.desktop-nav` some a partir de 980px e nada a substituía.

Agora, até 980px, o cabeçalho mostra a marca, o tema e um botão de menu. O menu (`#menu-celular`)
abre embaixo do cabeçalho com os mesmos links da `.desktop-nav` e, até 580px, também com o botão de
cadastro, só para o visitante. Ainda até 580px, um ícone de pessoa (`#atalho-da-conta`), sem texto,
fica entre o tema e o menu: abre o login do visitante e a conta de quem entrou, e o `aria-label`
diz "Entrar" ou "Minha conta". O Igor pediu o ícone no lugar do texto "Minha conta". Entre 581px e
980px, "Entrar" e o cadastro continuam no cabeçalho, porque cabem. O menu fecha ao escolher
um item, ao tocar fora do cabeçalho e no Esc, que devolve o foco ao botão. O cadastro aberto pelo
menu registra a origem `menu` em `cta_cadastro_aberto`.

O teste `menu do celular abre, leva às mesmas seções do computador e fecha` compara os links do
menu com os da `.desktop-nav`: seção nova no cabeçalho do computador entra nos dois. Como o JSDOM
não avalia media query, `test_cabecalho_do_celular_cabe_numa_linha_e_guarda_o_resto_no_menu` lê o
CSS e recusa a volta do botão de cadastro ao cabeçalho do celular.

### Cadastro do celular abre no formulário (11/11/2026)

Até 760px, o cadastro abria com o bloco verde de apresentação em cima: a marca, "Ative seu radar",
o título e o aviso de privacidade ocupavam cerca de 310px de uma tela de 667px, e o primeiro campo
ficava no limite de baixo. O Igor pediu que o primeiro clique mostrasse o funil. Agora, no celular,
o cadastro abre direto na barra de progresso, com o X ao lado dela, e na pergunta da etapa.

O bloco de apresentação perde o verde e vai para depois do formulário (`order: 1`). A marca e os
dois parágrafos somem, e o título "Seu perfil deixa cada busca mais certeira" fica só para leitor
de tela, recortado com `clip-path` e não com `display: none`, porque é ele que dá nome ao
`<dialog>` (`aria-labelledby`). O aviso de privacidade continua visível, como nota em cinza sob o
formulário: `test_aviso_de_privacidade_do_cadastro_aparece_tambem_no_celular` segue cobrando isso,
e `test_cadastro_no_celular_abre_no_formulario_e_leva_a_apresentacao_para_baixo` recusa a volta do
bloco para cima. No computador nada mudou.

### Campos com 16px na tela de toque (11/11/2026)

Os campos do cadastro, do login e da recuperação de senha herdavam os 12px do `.field`, que é o
tamanho do rótulo. O Safari do iPhone amplia a página quando foca um campo com menos de 16px e não
volta sozinho, então quem preenchia o cadastro ficava com a tela cortada dos lados. Em
`@media (pointer: coarse)`, `.field input` e `.field select` passam a 16px. A regra vale para todo
aparelho de toque, inclusive iPad, que também amplia, e não por largura de tela. Com mouse, os
campos seguem em 12px. `test_campos_na_tela_de_toque_tem_16px_para_o_iphone_nao_ampliar_ao_tocar`
confere a regra e recusa campo de digitar fora de um `.field`, que escaparia dela.

### Cancelar a edição do perfil (11/11/2026)

Ao tocar em "Editar perfil", as abas da conta somem e a primeira etapa não tem "Voltar". A única
saída era "Voltar ao site", que leva para a landing. Agora "Cancelar edição" (`#cancel-edit`) fica
sob os botões em todas as etapas da edição, e só nela. Ele passa por `recusarSeASessaoMudou`, relê o
perfil do banco com `perfilAtual` e mostra a conta pelo mesmo `mostrarEstadoDoPerfil` do
salvamento, sem gravar nada. O que foi mudado no formulário se perde, porque "Editar perfil"
sempre preenche o formulário de novo com o perfil salvo.

### Abas da conta no celular (11/11/2026)

Em 360px, as quatro abas somavam 458px e "Privacidade" ficava cortada. Os rótulos passaram a
"Perfil", "Entregas", "Dados" e "Privacidade", e até 620px cada aba divide a largura
(`flex: 1 1 auto`). Elas cabem juntas a partir de 320px, sem a página rolar para o lado. O
cabeçalho da conta usa a mesma margem de 14px do conteúdo, e "Voltar ao site" não quebra linha. A
rolagem horizontal continua como reserva, e nenhuma regra esconde aba
(`test_navegacao_da_conta_segue_visivel_no_celular_com_as_quatro_secoes`).

O título da página é o único nome da aba. Os cartões repetiam esse nome com outra frase: "Seus
dados / Dados e acesso" e "Privacidade / Ações sensíveis". Esses cabeçalhos saíram, e a frase sob o
título passou a dizer o que o cartão dizia. O cartão do perfil perdeu o ícone e o "Seu Radar",
porque a aba agora se chama Perfil. As linhas de privacidade subiram de `h3` para `h2`. O teste
confere que nenhum `h2`, `h3` ou rótulo de seção do painel repete o título. Um status como
"Entregas ativas" não conta como repetição.

"Excluir conta" usa o contorno vermelho de "Desvincular". O vermelho cheio fica só no "Confirmar"
da caixa de confirmação, onde a decisão acontece. O texto corrido e os botões da conta têm no
mínimo 14px, e os botões vermelhos têm 44px de altura.

Cada aba grava o próprio painel no endereço (`#account-data-panel`). Ao recarregar, o navegador
rolava até o painel e escondia o título sob o cabeçalho fixo do celular. Por isso, quando a página
termina de carregar (`load`) com a conta aberta numa aba, ela volta ao topo.

### Área marcada é filtro no texto do cadastro (30/11/2026)

O motor passou a não enviar vaga fora das áreas de interesse marcadas e a limitar a vaga remota
para quem escolhe presencial ([decisões do motor](decisoes-do-motor.md#limpeza-pela-avaliação-dos-envios-30112026)).
O cadastro dizia que a área marcada só dava prioridade e que a remota de outros lugares entrava
para quem não fosse presencial. Agora diz "Só chegam vagas das áreas que você marcar", pede para
marcar todas as aceitas ou deixar em branco, e que a remota, de qualquer lugar, só entra para quem
não escolhe presencial. `tests/test_product_copy.py` fixa os dois textos.

Em 01/12/2026 o motor ganhou a reserva do dia vazio: fora de computação, num dia sem nenhuma vaga
das áreas marcadas, até 3 do curso chegam com aviso
([decisões do motor](decisoes-do-motor.md#ajustes-antes-do-merge-01122026)). O texto passou a
"Chegam as vagas das áreas que você marcar; fora de computação, num dia sem nenhuma delas, chegam
até 3 do seu curso, com aviso", e o teste confere que a frase antiga ("Só chegam vagas das áreas
que você marcar.") saiu.
