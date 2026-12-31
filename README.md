# remove-ai-watermarks 1.1

Skill editorial para português brasileiro e inglês. Trabalha com TXT, Markdown,
RST e LaTeX em UTF-8. Python 3.9+ e biblioteca padrão. Sem Docker, servidor ou
chaves de API. Os scripts não usam rede. O agente pode processar texto na nuvem.

## Instalação

Na raiz deste repositório, escolha o agente. Os comandos criam links locais
e pressupõem que ainda não existe uma skill com esse nome.

~~~sh
mkdir -p "$HOME/.codex/skills"
ln -s "$PWD" "$HOME/.codex/skills/remove-ai-watermarks"
~~~

Para Claude Code, use o diretório ~/.claude/skills no lugar de ~/.codex/skills.
Abra uma nova sessão. No Codex use $remove-ai-watermarks e no Claude Code
/remove-ai-watermarks. Exemplos de pedidos ao agente:

~~~text
$remove-ai-watermarks learn-style --language pt-BR --genre technical ~/amostras
$remove-ai-watermarks personalize --intensity light --genre technical guia.rst --diff
$remove-ai-watermarks humanize --language en --intensity strong paper.tex
$remove-ai-watermarks update-style rascunho.md minha-revisao.md
$remove-ai-watermarks full --profile personal aula.md --diff
~~~

Use amostras próprias do mesmo gênero e idioma, em pasta separada, sem segredos.
O agente propõe um perfil em ~/.config/remove-ai-watermarks/profiles/pt-BR/technical.md
e aguarda aprovação. Para reverter uma preferência edite o perfil. Para ignorá-lo
use --profile default. Nenhum perfil pessoal acompanha o projeto.

## Uso local independente

~~~sh
python3 scripts/review.py audit guia.rst -o relatorio.json
python3 scripts/review.py clean guia.rst -o copia.rst --diff
python3 scripts/review.py validate guia.rst copia.rst --diff
python3 scripts/review.py learn-style ~/amostras
python3 scripts/review.py update-style rascunho.md revisado.md --diff
python3 -m unittest discover -s tests -v
~~~

Audit lista linha e coluna a partir de 1, sinal, descrição e proteção da linha.
Clean remove U+200B e U+FEFF adjacentes a espaço ASCII em prosa desprotegida.
Confira o diff antes de usar a cópia. O reconhecimento de marcação é parcial.
Validate compara linhas protegidas, alguns identificadores, números, termos
modais e finais de linha. Código 1 indica divergência ou erro, veja a mensagem.
Pode haver falsos positivos e omissões. Os comandos de estilo calculam métricas
aproximadas sobre texto corrido, sem recursão. O diff pode conter dados privados.

A revisão semântica, o perfil qualitativo e a inspeção de metadados textuais
são tarefas do agente descritas em SKILL.md. Para PDFs acadêmicos consulte a seção seguinte. Não há detector de autoria,
garantia de remoção de marcas estatísticas ou edição de documentos binários.

## Artigos em PDF (1.1)

Para aprender estilo, instale apenas o Poppler se faltar pdftotext
(macOS: brew install poppler, Debian: apt install poppler-utils).
Não exige bibliotecas Python externas. A extração é local e não altera os PDFs.

~~~sh
python3 scripts/review.py learn-style --input ~/Documents/writing-samples/pdf/en \
  --corpus-dir ~/Documents/corpus-en-v1 -o ~/Documents/metricas-en-v1.json
~~~

Aceita também um PDF individual. A pasta de saída e o relatório devem ser novos.
Sem --corpus-dir a extração ocorre em memória. A pasta de entrada é lida sem
recursão e pode misturar formatos. Não guarde nela cópias convertidas dos artigos.
O relatório inclui os nomes dos PDFs e as seções selecionadas. Guarde-o em local privado.

Para selecionar sua contribuição em paper.pdf, crie paper.json ao lado dele:

~~~json
{
  "language": "en",
  "genre": "academic",
  "year": 2019,
  "authorship": "coauthored",
  "ai_assisted": false,
  "include_sections": ["Introduction", "Implementation"],
  "exclude_sections": ["Background"]
}
~~~

Somente include_sections e exclude_sections filtram o conteúdo. Os demais
campos são informativos. Seções solicitadas ausentes interrompem a análise.
Revise o Markdown exportado antes de aceitar um perfil. Para usar o agente:

~~~text
$remove-ai-watermarks learn-style --language en --genre academic --input ~/Documents/writing-samples/pdf/en
~~~

Veja [limitações e conferência](references/academic-extraction.md).
