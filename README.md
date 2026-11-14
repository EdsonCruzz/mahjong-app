# 🀄 Mahjong — por Edson Cruz

**Mahjong Solitaire clássico** para Android (e navegador), fiel ao conjunto tradicional chinês de **144 peças**, com visual elegante, jogabilidade simples por toque e **três níveis de dificuldade**: Fácil, Intermediário e Avançado.

> **Criador:** Edson Cruz · **Versão:** 1.0.0 · **Pacote Android:** `com.edsoncruz.mahjong`

<p align="center">
  <img src="docs/inicio.png" width="220"> <img src="docs/jogo-retrato.png" width="220"> <img src="docs/niveis.png" width="220">
</p>
<p align="center"><img src="docs/jogo-paisagem.png" width="680"></p>

## 📲 Instalar no celular

1. Baixe o APK: **[release/Mahjong-EdsonCruz.apk](release/Mahjong-EdsonCruz.apk)** (no GitHub, abra o arquivo e toque em *Download raw file*).
2. Abra o arquivo no celular. Se o Android pedir, permita **“Instalar apps desconhecidos”** para o navegador/gerenciador de arquivos.
3. Toque em **Instalar** e depois em **Abrir**. O jogo funciona 100% offline.

Requisitos: Android 5.0 (API 21) ou superior. O app tem cerca de 400 KB.

## 🎮 Como jogar

- Remova todas as peças formando **pares de peças iguais**.
- Uma peça só pode ser usada se estiver **livre**: sem nenhuma peça por cima **e** com o lado esquerdo **ou** direito desimpedido.
- **Flores** combinam com qualquer outra flor e **Estações** com qualquer outra estação.
- Toda partida gerada tem **solução garantida** (o tabuleiro é montado de trás para frente).

## ⭐ Recursos

| Recurso | Detalhes |
|---|---|
| Peças fiéis | Círculos 1–9, Bambus 1–9 (o 1 é o pássaro), Caracteres 一–九 萬, Ventos 東南西北, Dragões 中 發 白, Flores 梅蘭菊竹 e Estações 春夏秋冬 — todas desenhadas em vetor |
| 3 níveis | **Fácil** (tabuleiros menores, peças bloqueadas escurecidas, ajudas ilimitadas, embaralha sozinho quando trava) · **Intermediário** (tabuleiros clássicos de até 144 peças; 5 dicas, 10 desfazer, 3 embaralhar) · **Avançado** (pilhas altas e densas; 2 dicas, 3 desfazer, 1 embaralhar) |
| 12 tabuleiros | Fácil: Pirâmide, Ponte, Flor de Lótus, Coração · Intermediário: Tartaruga (clássico), Borboleta, Castelo, Templo · Avançado: Dragão, Fortaleza, Torres, Estrela |
| Ajudas | Dica inteligente (prioriza pares que liberam mais peças), Desfazer, Embaralhar com solução garantida |
| Pontuação | Combo por pares rápidos (até ×6), multiplicador por nível, bônus de tempo e de vitória, até 3 estrelas por tabuleiro |
| Progresso | Partida salva automaticamente (continue de onde parou), recordes, estatísticas por nível e sequência de vitórias |
| Desafio diário | Um tabuleiro novo por dia, igual para todos |
| Conforto | Retrato e paisagem (em retrato, tabuleiros largos são girados para peças maiores), 4 temas de mesa, números nos cantos das peças, sons e música ambiente sintetizados, vibração |

## 🏗️ Arquitetura

```
www/                     Jogo em HTML5 + JavaScript puro (sem dependências)
  index.html             Telas: início, níveis, jogo, modais
  css/style.css          Visual: feltro, peças 3D, animações, temas
  js/tiles.js            As 144 peças e o desenho SVG de cada face
  js/layouts.js          12 tabuleiros (mapas ASCII em camadas) e regras dos níveis
  js/engine.js           Regras, geração solucionável, reembaralhar, dica inteligente
  js/audio.js            Efeitos e música via Web Audio API
  js/app.js              Interface, pontuação, salvamento, estatísticas
android/                 Wrapper Android nativo (WebView em tela cheia, botão voltar, vibração)
build-apk.sh             Compila e assina o APK sem Gradle (aapt2 + javac + dx + apksigner)
tools/make-icons.js      Gera os ícones do app
release/                 APK pronto para instalar
```

**Coordenadas:** cada peça ocupa 2×2 “meias-unidades”, o que permite peças intercaladas (como as pontas da Tartaruga). Uma peça é bloqueada por cima por qualquer peça da camada seguinte que a sobreponha, e lateralmente por peças na mesma camada a exatamente uma peça de distância.

**Geração com solução garantida:** a partir do tabuleiro cheio, o motor remove repetidamente dois espaços livres aleatórios (com preferência por peças mais altas para evitar becos sem saída) e atribui a eles um par de faces. A ordem inversa dessa remoção é uma solução válida.

## 🔧 Compilar

Jogar no navegador: abra `www/index.html`.

Gerar o APK (Ubuntu/Debian):

```bash
sudo apt-get install aapt apksigner zipalign dalvik-exchange android-sdk-platform-23 openjdk-17-jdk
./build-apk.sh          # gera release/Mahjong-EdsonCruz.apk
```

O workflow `.github/workflows/build-apk.yml` também compila o APK automaticamente no GitHub Actions a cada push (aba *Actions* → artefato *Mahjong-EdsonCruz-apk*). Para manter sempre a mesma assinatura (e poder atualizar o app sem desinstalar), cadastre o keystore nos *secrets* `KEYSTORE_BASE64` e `KS_PASS`.

---

© Edson Cruz. Todos os direitos reservados.
