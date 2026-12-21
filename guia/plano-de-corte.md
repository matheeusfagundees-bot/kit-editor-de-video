# plano.json (quem escreve é a IA)

Tempos em segundos. `trechos` usa o tempo do bruto; `b_roll`, `efeitos` e `titulo_ate` usam o tempo do vídeo pronto.

| Campo | O que faz |
|---|---|
| `formato` | `9:16`, `4:5`, `1:1` ou `16:9` |
| `titulo`, `titulo_ate` | frase no alto e até que segundo fica (padrão 4) |
| `legenda` | `true` ou `false` |
| `destaques` | palavras que saem grandes e coloridas, uma por item |
| `correcoes` | `{"palavra ouvida errada": "certa"}`; `""` esconde a palavra |
| `musica`, `musica_ini`, `musica_abaixo_db` | arquivo, segundo em que começa e quanto fica abaixo da voz (padrão 16) |
| `trechos` | na ordem final: `arquivo`, `ini`, `fim`; opcionais `velocidade` (0.5 a 2), `zoom`, `x`, `y` (enquadramento, 0 a 1) |
| `b_roll` | `arquivo` (vídeo ou foto), `em`, `dur`, `ini` |
| `efeitos` | `arquivo`, `em`, `volume_db` (padrão -12) |
| `estilo` | `tamanho`, `cor`, `cor_destaque`, `altura_legenda`, `altura_titulo`, `tamanho_titulo`, `zoom_alternado` |

Arquivos são procurados em `_bastidores/`, `_bastidores/entrada/`, na raiz do kit e em `biblioteca/`.
O volume final já sai em -14 LUFS.
