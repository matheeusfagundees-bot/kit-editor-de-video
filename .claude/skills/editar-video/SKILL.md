---
name: editar-video
description: Edita vídeo do bruto ao pronto (decupar, cortar pausas e erros, legenda, título, B-roll, música, efeitos, conferência). Use quando pedirem para editar, cortar, legendar, decupar ou ajustar um vídeo, Reels, depoimento, convite ou react.
---
`PY` é o Python do kit (ver CLAUDE.md).

1. **Criar:** `PY ferramentas/video.py novo "nome"`. Copie o bruto para `_bastidores/entrada/brutos/` e escreva o pedido em `_bastidores/pedido.md`. Nomes próprios vão em `_bastidores/vocabulario.txt`, para a transcrição acertar.
2. **Decupar:** `PY ferramentas/video.py decupar projetos/<pasta>` (`--modelo small` é mais rápido).
3. **Escolher a história:** leia `falas.txt` inteiro. Tire erros, repetições e conversa com a câmera. Abra com a frase mais forte. Leia o formato em `guia/formatos.md`.
4. **Escrever o plano:** edite `_bastidores/plano.json` (campos em `guia/plano-de-corte.md`). Para cortar no meio de uma fala, use os tempos de `palavras.json`.
5. **Rascunho:** `montar projetos/<pasta> --rascunho`. **Final:** o mesmo, sem `--rascunho`.
6. **Conferir:** `conferir <video> --ouvir`. Abra a folha de quadros, compare o que se ouve com o plano e corrija antes de mostrar.
7. **Entregar:** caminho do vídeo, duração, o que decidiu e o que falta. Anote o retorno dele em `pedido.md`.

Pedido além do que o plano faz (rosto em círculo, máscara, limpeza de ruído): veja `motores-avancados/LEIA-ME.md` e escreva um script no projeto.
