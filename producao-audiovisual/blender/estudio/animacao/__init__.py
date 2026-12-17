"""Biblioteca de animação do protagonista (coesão entre episódios).

Módulos (os de cima usam bpy; `logica` é puro e testável):
  poses      parado(p, seg) — a pose de partida e de chegada de toda ação
  base       fala (visemas), piscar_auto, respirar, olhar_para, microsacadas, vida
  reacoes    susto, facepalm, sei_la, comemorar, raiva, cochilar, olhar_camera, desmaiar
  locomocao  andar (pés plantados), sentar/levantar, deitar
  maos       segurar, celular_na_mao, pegar/soltar, apontar_para, mostrar_produto
  veiculos   Bicicleta(objs['bike'], p): pedalar (corpo e bicicleta andam juntos), descer, montar
  ciclismo   plano puro da pedalada (escala, caminho, inclinação, pés e mãos); testável sem Blender
  registro   @acao: índice (seção "acoes" do catálogo)

Tempos em segundos; timing (antecipação, exagero, assentamento) em estudio/estilo.py.
Regra: chame base.vida(...) DEPOIS de toda a animação manual (ela lê as curvas para não apagar nada).
"""
