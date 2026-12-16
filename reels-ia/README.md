# Reels com cena de IA + foto real (@fourthday_)

Regras de produção combinadas em 2026-12-16. Este repositório é público: estratégia e números ficam
na pasta privada do projeto (`/mnt/project-files/fourthday/registro-2026-12-16.md`).

## Pedido do Adriano
- O Claude cria a cena no Google Flow e monta o Reel; ele não precisa gravar.
- A cena que ele descreveu: o celular vira para o telescópio, aproxima, o telescópio foca no céu, e o vídeo termina com um convite para comentar.
- O telescópio dele é **preto**. Nas cenas do Flow, sempre preto.
- **Nunca compartilhar no Facebook.** Vale para todo post da @fourthday_ (ver abaixo).

## Como montar
1. **Parte 1 (IA, ~8 s):** cena no Flow que termina com a lente enchendo a tela. Veo 3.1 Lite, 9:16, 10 créditos.
2. **Parte 2 (~17 s):** a revelação com uma **foto real do Seestar dele**. O céu do objeto nunca é gerado por IA.
3. **Textos:** gancho até 3 s; "Cena ilustrativa feita com IA" na parte 1; "Foto real: @fourthday_ · Seestar S50" na parte 2; um versículo; pergunta final para comentar.
4. Exemplo completo, com prompt e scripts: `2026-12-16-orion/`.

Os scripts são o registro do piloto: usam caminhos locais e precisam de ajuste para rodar de novo.

## Ao publicar
- **Rótulo de IA no post: ligado** (vídeo realista com IA; sem ele o Instagram deixa de recomendar a novos públicos). Na API: `is_ai_generated=true` ao criar o container. O `fourthday.py` ainda não envia esse parâmetro, então **não coloque estes Reels em `queue/`**. O piloto foi programado pelo Instagram na web.
- Reels só com fotos reais não são vídeo realista de IA e não precisam desse rótulo.
- **Facebook: desligado.** Em Reel agendado à mão, conferir "Compartilhar em" desligado antes de programar.
- Corte 9:16 (o Instagram na web abre em 1:1). Envio pelo navegador: até 3,8 MB.

## Feito em 2026-12-16
- Reel "Essa lente discorda" (Órion, 25 s) programado para 16/12 às 20h. Legenda escrita pelo Adriano, só isto: "De qual cidade você está lendo hoje?"
- Foto de perfil trocada: Terra metade dia, metade noite, com o Brasil no centro, montada com mapas de satélite (não é IA).
- Rótulo de perfil "Perfil gerado por IA" removido: ele indica uma pessoa gerada por IA, e a conta não apresenta nenhuma.
- Compartilhamento automático com o Facebook desligado para Reels, posts e stories.
