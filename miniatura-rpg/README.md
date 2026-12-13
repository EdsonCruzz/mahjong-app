# Cavaleiro do Sol — miniatura de RPG (28–32 mm)

Miniatura **original** de paladino em armadura de placas no estilo dos RPGs de fantasia medieval:
elmo fechado com viseira, ombreiras articuladas, capa vermelha ao vento, espada longa na mão direita
e escudo com um sol dourado no braço esquerdo, sobre uma base redonda de 25 mm com calçamento de pedras.

![Prévia](previews/previa_grade.jpg)

## Arquivos

| Arquivo | Para que serve |
|---|---|
| `cavaleiro_do_sol.stl` | Impressão. Sólido único e fechado, em milímetros, pronto para fatiar (resina ou FDM). |
| `cavaleiro_do_sol.3mf` | Impressão multicolorida. A mesma peça dividida em 6 cores, cada uma como uma parte separada. |
| `cavaleiro_do_sol.glb` | Ver no celular Android, no navegador ou em visualizadores 3D (versão leve, colorida). |
| `cavaleiro_do_sol.usdz` | Ver no iPhone/iPad: toque no arquivo no app **Arquivos** (Visualização Rápida, com RA). |
| `previews/` | Imagens renderizadas (pintada e em resina, vários ângulos). |
| `relatorio_validacao.json` | Resultado de todas as verificações automáticas dos arquivos. |
| `src/` | Código que gera tudo a partir do zero (ver "Como regenerar"). |

## Medidas

| | |
|---|---|
| Escala | heroica 28–32 mm: **30 mm da sola aos olhos** (≈ 1:57) |
| Altura total | 36,1 mm (do fundo da base ao topo do elmo) |
| Base | redonda, 25 mm de diâmetro × 3,4 mm, com chanfro de 0,55 mm |
| Pegada | 28,6 × 25,2 mm (a ponta da espada passa 3,6 mm da borda da base) |
| Volume | 2,76 cm³ (≈ 2,8 ml de resina sem suportes) |
| Malha | 642.140 triângulos, desvio máximo de 0,011 mm em relação à malha de referência |

## Como imprimir

**Resina (recomendado para este tamanho)**
- Camadas de 0,03–0,05 mm. Não precisa ocar: a peça é pequena e maciça.
- Incline a peça 30–45° com as costas da capa voltadas para a plataforma e use suportes finos
  nas costas da capa, sob o braço da espada e sob a borda inferior do escudo.
- Teste no PrusaSlicer (perfil SL1 padrão, camadas de 0,05 mm, suportes automáticos e base):
  fatiou sem erros, cerca de 5,4 ml de resina contando suportes e base.

**FDM (filamento)**
- Bico de 0,2 mm e camadas de 0,08 mm, ou aumente a escala para 150–200% e use bico de 0,4 mm.
- Suportes automáticos (de preferência em árvore) para os braços, o escudo e a capa.
- Teste no PrusaSlicer (bico 0,2 mm, camadas de 0,08 mm, suportes automáticos): fatiou sem erros,
  1,2 m de filamento, cerca de 2 h 19 min.

**Partes delicadas:** a lâmina tem núcleo de ~0,87 mm e gume de ~0,33 mm; a guarda tem 0,55–0,6 mm.
As partes finas foram engrossadas para a impressão: escudo ~0,87 mm (~1,2 mm na borda), capa 0,7 mm
(1,0 mm na barra) e abas das ombreiras ~0,45 mm.

## Cores (3MF)

| Filamento | Parte | Cor |
|---|---|---|
| 1 | Aço (armadura, elmo, lâmina) | `#A8ADB5` |
| 2 | Dourado (emblema, rebites, guarda e pomo) | `#D4A940` |
| 3 | Capa (tecido vermelho) | `#7A1218` |
| 4 | Campo do escudo (azul) | `#1C366B` |
| 5 | Couro (cinto, empunhadura, tiras do escudo) | `#5C3A23` |
| 6 | Base (pedras) | `#6E6B66` |

- **PrusaSlicer:** ao abrir, responda **Sim** para carregar como um objeto de várias partes.
  As faces já vêm pintadas com os filamentos 1 a 6 (pintura multimaterial).
- **Bambu Studio / OrcaSlicer:** as 6 partes chegam separadas e nomeadas; atribua um filamento a cada parte.
- **Cura:** as partes chegam como um grupo de malhas; atribua uma extrusora a cada uma.
- As partes encaixam exatamente: a soma dos volumes é igual ao volume do STL (diferença de 0,001 mm³).
- Para pintar à mão, use o `.stl` e as imagens em `previews/` como guia de cores.

## Ver no celular

- **Visualizador interativo:** a página criada nesta conversa (link enviado no chat) abre no app do Claude ou no navegador.
  Gire com o dedo, aproxime com a pinça e alterne entre "Pintado" e "Resina".
- **iPhone/iPad:** abra `cavaleiro_do_sol.usdz` pelo app Arquivos; o botão **RA** coloca a miniatura em tamanho real na mesa.
- **Android:** abra `cavaleiro_do_sol.glb` em um visualizador de GLB/glTF.

## Verificações feitas

Todos os arquivos foram relidos do disco e conferidos (`src/validate_files.py`, resultado em `relatorio_validacao.json`):

- **STL:** binário válido, 642.140 triângulos, fechado (watertight), orientação consistente, 1 casca,
  0 arestas não-manifold, 0 bordas abertas e 0 auto-interseções. O PrusaSlicer 2.7.2 também informa `manifold = yes`.
- **3MF:** leitura pelo lib3mf 2.5 em modo estrito sem avisos. As 6 partes estão fechadas e orientadas,
  com materiais e cores corretos e imagem de pré-visualização embutida.
- **Fatiamento real:** sem erros no PrusaSlicer 2.7.2, em resina (SL1) e em FDM.
- **Malha:** 42 bolhas de ar microscópicas fechadas dentro da peça foram removidas. O fundo da base foi
  retriangulado para eliminar triângulos dobrados.

## Como regenerar (Python 3)

Dependências: `numpy scipy scikit-image trimesh manifold3d pymeshlab pillow lib3mf usd-core` e Blender 4 para as imagens.

```bash
cd src
python3 export.py   ../build 0.28 715000      # malha, redução, validação e partes coloridas
python3 make_3mf.py ../build ../cavaleiro_do_sol.3mf ../cavaleiro_do_sol.stl ../previews/thumbnail_3mf.png
python3 export_mobile.py ../build ../cavaleiro_do_sol.glb ../cavaleiro_do_sol.usdz 260000
python3 final_renders.py ../build ../previews 96
python3 validate_files.py ../cavaleiro_do_sol.stl ../cavaleiro_do_sol.3mf ../cavaleiro_do_sol.glb ../cavaleiro_do_sol.usdz
```

- `knight.py` — o modelo: pose, armadura, capa, espada, escudo e base, descritos como campos de distância assinada (SDF).
- `sdfkit.py` — primitivas e operações SDF. `mesher.py` — marching cubes em blocos, com malha sempre fechada.
- `export.py` — malha final, redução de triângulos, validação e divisão exata em partes coloridas (booleanas com manifold3d).
- `make_3mf.py` — escreve o 3MF (núcleo 3MF 1.3 + cores) e o STL binário.
- `export_mobile.py` — GLB e USDZ leves para celular. `final_renders.py` — imagens (Blender Cycles),
  usando a cena de `render_blender.py`. `preview.py` — prévia rápida em baixa resolução durante a modelagem.
- `build_viewer.py` e `../viewer/index.template.html` — a página do visualizador 3D
  (`python3 build_viewer.py ../build .. ../build/viewer`, que gera `index.html` com o `.glb` ao lado).

---

Personagem e modelo originais, criados do zero por código; não usam marcas, nomes nem personagens de terceiros.
Uso pessoal livre (imprimir, pintar, jogar).
