# Chaveiro abridor de latinha — meio brigadeiro

Chaveiro **original** em forma de brigadeiro cortado verticalmente ao meio. De um lado fica a bolinha coberta
de granulado dentro da forminha dourada de papel plissado. Do outro, a face do corte mostra a massa de chocolate
com o anel de granulado. A forminha se prolonga numa ponta fina em rampa, que funciona como **abridor de lacre
de latinha**: ela levanta o anel do lacre sem precisar da unha. O furo no alto é para a argola do chaveiro.

> Uma peça de plástico não consegue cortar a tampa de metal de uma lata. Por isso, o "abridor" aqui é o
> levantador do anel do lacre, que é o que se usa nas latas de refrigerante e de cerveja.

![Prévia](previews/previa_grade.jpg)

## Arquivos

| Arquivo | Para que serve |
|---|---|
| `chaveiro_brigadeiro.stl` | Impressão em uma cor. Peça única e fechada, em milímetros, já deitada com o corte para baixo. |
| `chaveiro_brigadeiro.3mf` | Impressão em 3 cores (massa, granulado e forminha), com as faces já pintadas e imagem de prévia. |
| `chaveiro_brigadeiro.glb` | Ver no celular Android, no navegador ou em visualizadores 3D (versão leve, colorida). |
| `chaveiro_brigadeiro.usdz` | Ver no iPhone/iPad: toque no arquivo no app **Arquivos** (Visualização Rápida, com RA). |
| `previews/` | Imagens renderizadas e o teste de fatiamento camada a camada (`fatiamento_camadas.png`). |
| `relatorio_validacao.json` | Resultado de todas as verificações automáticas: malha, medidas, arquivos e fatiamento. |
| `src/` e `viewer/` | Código que gera tudo do zero e o modelo da página do visualizador 3D. |

## Medidas

| | |
|---|---|
| Tamanho | 31,3 × 40,4 × 15,7 mm (largura × comprimento × espessura) |
| Brigadeiro | 2,8 cm de diâmetro: um brigadeiro pequeno de verdade (o tradicional tem cerca de 3,5 cm e o mini, 2,5 cm) |
| Ponta abridora | 13 mm além da forminha, em rampa de 0,2 mm por mm. Espessura: 0,9 mm a 0,3 mm da ponta, 1,0 mm a 1 mm e 1,8 mm a 5 mm. Largura: 3,2 mm a 0,3 mm da ponta e 9,4 mm a 5 mm |
| Furo da argola | 5,0 mm, com chanfro de 5,8 mm na face apoiada. A parede acima do furo tem 3,2–3,7 mm perto da mesa e 2,2 mm a 6 mm de altura |
| Volume | 6,79 cm³: 8,4 g se fosse maciço, cerca de 4,6 g de PETG com 3 paredes e 20% de preenchimento |
| Malha | 571.700 triângulos, com desvio máximo de 0,010 mm em relação à malha de referência |

## Como abrir a latinha

1. Encaixe a ponta fina sob a ponta do anel do lacre, com a face lisa (o lado do corte) virada para a tampa.
2. Apoie a face lisa na borda da lata: ela vira o ponto de apoio da alavanca.
3. Empurre o brigadeiro para baixo. A ponta sobe, levanta o anel e o lacre abre.

A ponta foi dimensionada para a tampa padrão das latas de 350 ml (tampa 202). Nela, a ponta do anel fica pelo
menos 1,27 mm acima da tampa, então a ponta do chaveiro, com 0,9 mm, entra no vão e a rampa levanta o anel.
A borda da lata fica cerca de 4,5 mm acima da tampa e serve de apoio (ver "Fontes").

## Como imprimir

- **Posição:** face do corte para baixo, direto na mesa (o arquivo já vem assim). Não precisa de suporte:
  só 2,7 mm² da superfície têm inclinação acima de 60°.
- **Material:** PETG é o ideal, porque a ponta flexiona sem quebrar; PLA também funciona.
  Evite resina, que é quebradiça demais para uma alavanca.
- **Fatiamento:** bico de 0,4 mm, camadas de 0,2 mm (ou 0,16 mm para mais detalhe no granulado),
  3 paredes e 20% de preenchimento.
- **Primeira camada:** a ponta tem 0,8–0,9 mm na extremidade. Deixe a compensação de "pé de elefante"
  em no máximo 0,1–0,2 mm e não use "ironing".
- **Argola:** de 20–25 mm ou maior, ou um mosquetão pequeno. O furo atravessa a cúpula inclinada e tem
  de 9 a 13 mm de comprimento (o lado mais curto fica para fora, onde a argola apoia).
- **Teste real no PrusaSlicer 2.7.2** (bico de 0,4 mm, camadas de 0,2 mm, PETG, sem suporte):
  - Fatiou sem erros em 78 camadas, cerca de 31 min e 1,5 m de filamento (~4,6 g).
  - O G-code foi relido e comparado com o corte do modelo em cada camada. A ponta sai impressa até 0,01 mm
    da extremidade, e as paredes seguem o relevo do granulado.
  - Só ficam de fora as pontinhas finais de alguns grãos no topo, mais finas que um filete de 0,4 mm
    (cerca de 0,02% do volume).

## Cores (3MF)

| Filamento | Parte | Cor |
|---|---|---|
| 1 | Massa de chocolate (o corte) | `#6B3A22` |
| 2 | Granulado | `#2A1810` |
| 3 | Forminha dourada e ponta abridora | `#C9A043` |

- **PrusaSlicer:** as faces já vêm pintadas com os filamentos 1 a 3 (pintura multimaterial). Se ele perguntar
  se deve carregar como um único objeto de várias partes, responda **Sim**. No teste com uma impressora de
  3 extrusoras e torre de limpeza, o arquivo fatiou usando as 3 cores (147 trocas, cerca de 1 h 12 min).
- **Bambu Studio / OrcaSlicer:** as 3 partes chegam separadas e nomeadas; atribua um filamento a cada uma.
- **Cura:** as partes chegam como um grupo de malhas; atribua uma extrusora a cada uma.
- As partes encaixam exatamente: a soma dos volumes é igual ao volume do STL (diferença de 0,009 mm³).
- Para uma cor só, use o `.stl`: o granulado e as pregas da forminha aparecem em relevo.

## Ver no celular

- **Visualizador interativo:** a página criada nesta conversa (link enviado no chat) abre no app do Claude ou
  no navegador. Gire com o dedo, aproxime com a pinça, vire para ver o corte e alterne entre "Colorido" e "Uma cor".
- **iPhone/iPad:** abra `chaveiro_brigadeiro.usdz` pelo app Arquivos; o botão **RA** coloca o chaveiro em tamanho real na mesa.
- **Android:** abra `chaveiro_brigadeiro.glb` em um visualizador de GLB/glTF.

## Verificações feitas

Os resultados completos estão em `relatorio_validacao.json`.

- **STL** (relido do disco por `src/validate_files.py`): binário válido com 571.700 triângulos, fechado
  (watertight), orientação consistente, 1 casca, 0 arestas não-manifold, 0 bordas abertas e 0 auto-interseções.
- **3MF:** lido pelo lib3mf em modo estrito, sem avisos. As 3 partes estão fechadas e orientadas, com
  materiais e cores corretos e imagem de prévia embutida.
- **Medidas funcionais** (`src/measure.py`, em cortes planos da malha final): a espessura da ponta
  confere com o projeto em todos os pontos medidos, e o furo tem 5,0 mm.
- **Fatiamento real:** sem erros no PrusaSlicer 2.7.2, sem suporte, com a ponta e o granulado conferidos
  camada a camada. O 3MF fatia em 3 cores.
- **Malha:**
  - A redução de triângulos tinha dobrado 4 triângulos na parede do furo; eles foram removidos e o buraco refeito.
  - Nenhum grão de granulado atravessa a forminha: todos os grãos sob a borda ficam pelo menos 0,11 mm
    por dentro do papel.

## Fontes das medidas

- **Patente US 7.909.196** (Rexam): a ponta do anel do lacre fica mais de 0,050 pol (1,27 mm) acima do painel da tampa.
- **Especificação da tampa CMI 202:** rebaixo de 0,270 pol (6,9 mm) e altura de borda de 0,080 pol.
  Com a altura de referência do painel, a borda fica cerca de 4,5 mm acima da tampa.
- **Brigadeiro:**
  - O tradicional tem cerca de 20 g e 3,5 cm (forminha nº 4); o mini, cerca de 10 g e 2,5 cm (forminha nº 5).
  - A forminha de papel tem boca de cerca de 3,2 cm, fundo de 2,2 cm e altura de 1,6 cm.
- **Abridores impressos à venda:** PETG é o material mais recomendado, por flexionar sem quebrar.

## Como regenerar (Python 3)

Dependências: `numpy scikit-image trimesh manifold3d pymeshlab pillow lib3mf usd-core shapely matplotlib`.
As imagens precisam do Blender 4, e o teste de fatiamento, do PrusaSlicer 2.7.

```bash
cd src
python3 export.py ../build 0.05 800000 0.08     # malha, redução, corte, validação e partes coloridas
python3 measure.py ../build/solid_mm.npz ../build/medidas.json
python3 renders.py ../build ../build/renders 96  # imagens (Blender Cycles) e thumbnail_3mf.png
python3 make_3mf.py ../build ../chaveiro_brigadeiro.3mf ../chaveiro_brigadeiro.stl ../build/renders/thumbnail_3mf.png
python3 export_mobile.py ../build ../chaveiro_brigadeiro.glb ../chaveiro_brigadeiro.usdz 110000
python3 slice_check.py ../chaveiro_brigadeiro.stl ../build/fatiamento ../chaveiro_brigadeiro.3mf
python3 validate_files.py ../chaveiro_brigadeiro.stl ../chaveiro_brigadeiro.3mf ../chaveiro_brigadeiro.glb ../chaveiro_brigadeiro.usdz
python3 build_viewer.py ../build ../build/medidas.json .. ../build/viewer
```

- `brigadeiro.py` — o modelo, descrito como campos de distância assinada (SDF):
  - bolinha com leve irregularidade e 466 grãos de granulado espalhados sem sobreposição;
  - forminha plissada, ponta abridora em rampa e furo com chanfro.
- `sdfkit.py` — primitivas e operações SDF. `mesher.py` — marching cubes em blocos, com malha sempre fechada.
- `export.py`:
  - malha final, redução de triângulos e corte exato no plano da mesa;
  - reparo de triângulos dobrados e validação;
  - divisão exata em partes coloridas (booleanas com manifold3d).
- `measure.py` — medidas funcionais: perfil da ponta, furo da argola, áreas em balanço e área de apoio.
- `slice_check.py` — fatia no PrusaSlicer, relê o G-code e compara cada camada com o corte do modelo.
  Também fatia o 3MF em 3 cores.
- `make_3mf.py` — escreve o 3MF (cores e pintura multimaterial) e o STL binário.
- `export_mobile.py` — GLB e USDZ leves para celular.
- `renders.py` — imagens, usando a cena de `render_blender.py`. `validate_files.py` — relê e confere os arquivos entregues.
- `build_viewer.py` e `../viewer/index.template.html` — a página do visualizador 3D. Ela gera `index.html` com
  `modelo.json` ao lado, que é o GLB em base64.

---

Modelo original, criado do zero por código; não usa marcas, nomes nem personagens de terceiros.
Uso pessoal livre.
