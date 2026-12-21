# Como funciona o nosso agente geral

É a mesma IA, com uma pasta bem organizada. Quatro peças:

1. **`CLAUDE.md`**: o manual que ela lê toda vez. Quem você é, como trabalha e o que nunca fazer.
2. **Skills** (`.claude/skills/`): uma receita por tipo de trabalho.
3. **Ferramentas**: scripts que fazem sempre igual o que se repete.
4. **Memória**: cada correção vira regra escrita, com o motivo, para não errar de novo.

O que aprendemos:
- Pedir com exemplo ou referência funciona melhor do que descrever.
- A IA entrega algo pronto e você reage. É mais rápido do que responder perguntas.
- O que sai para fora (postar, enviar) espera o seu ok.
- Senha e chave nunca ficam em arquivo da pasta.

Para criar outra receita, peça: "Transforma o que acabamos de fazer numa skill".
Extra para a IA assistir a vídeos de referência: https://github.com/bradautomates/claude-video
