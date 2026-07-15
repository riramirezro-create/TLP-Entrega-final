# -*- coding: utf-8 -*-
import random
import sys
import json
import Tkinter as tk      # Python 2.7: libreria grafica
import tkMessageBox       # Python 2.7: cuadros de dialogo

# ==============================================================================
# [PARTE C - CONSTANTES DE LA CUADRÍCULA Y JUEGO]
# ==============================================================================
# Ajustamos para hacer el mapa más grande y los tanques más pequeños
CELL_SIZE = 20    # Pixeles por celda (antes 40)
GRID_COLS = 30    # Columnas del tablero logico (antes 13)
GRID_ROWS = 30    # Filas del tablero logico (antes 16)
TICK_MS   = 100   # Un poco más rápido el game loop para mayor fluidez


class TankEntity(object):
    def __init__(self, spec, start_x, start_y):
        self.id = spec['id']
        self.type = spec['type']
        self.color = spec['color']
        self.matrix = spec['matrix']
        
        self.hp = spec['hp']
        self.max_hp = spec['hp']
        self.x = start_x
        self.y = start_y

    def take_damage(self, amount):
        self.hp -= amount
        if self.hp < 0:
            self.hp = 0

    def heal(self, amount):
        self.hp += amount
        if self.hp > self.max_hp:
            self.hp = self.max_hp


class Proyectil(object):
    def __init__(self, x, y, dy, owner, color="YELLOW"):
        self.x     = x
        self.y     = y
        self.dy    = dy
        self.owner = owner
        self.color = color

    def mover(self):
        self.y += self.dy

    def fuera_del_tablero(self):
        return self.y < 0 or self.y >= GRID_ROWS


class BrickTanksRuntime(object):
    def __init__(self, config_data):
        self.config = config_data
        self.player = None
        self.enemies = []
        
        # Límite del martillo (Máximo 3 veces)
        self.hammer_spawned = False
        self.hammer_heal_points = 2
        self.hammer_spawn_count = 0
        self.hammer_max_spawns = 3
        
        self.score = 0
        self.boss_spawned = False
        self.game_state = "NORMAL"  # "NORMAL", "BOSS_WARNING", "BOSS_PHASE"
        self.boss = None
        self.warning_timer = 0      # Temporizador para el mensaje del jefe

        self.projectiles = []

        self.enemy_spec_pending = None
        self.enemy_spawn_timer  = 0
        self.enemy_spawn_rate   = 20    # Más rápido para mantener la oleada

        self.enemy_move_timer   = 0
        self.enemy_move_rate    = 10    # Enemigos se mueven un poco más seguido
        
        self.boss_move_timer = 0
        self.boss_move_rate = 8         # Velocidad de movimiento del jefe

        self.setup_entities()            

    def setup_entities(self):
        for shape_id, spec in self.config.items():
            if spec.get('type') == 'PLAYER':
                # Lo colocamos más abajo debido a que ahora la cuadrícula es de 30 filas
                self.player = TankEntity(spec, start_x=13, start_y=26)
            elif spec.get('type') == 'ENEMY':
                self.enemy_spec_pending = spec

    def check_transitions(self):
        event_key = "EVENT_TARGET_SCORE"
        
        if event_key in self.config and self.game_state == "NORMAL":
            event_spec = self.config[event_key]
            target_score = event_spec.get("score_target", 1000)
            
            if self.score >= target_score:
                self.game_state = "BOSS_WARNING"
                self.warning_timer = 30  # El mensaje durará unos segundos
                self.event_spec_temp = event_spec # Guardamos para spawnear luego

    def spawn_boss(self, event_spec):
        if not self.boss_spawned:
            self.enemies = []  # Limpia enemigos restantes
            
            for action in event_spec.get("actions", []):
                if action["action"] == "SPAWN":
                    boss_id = action["target"]
                    if boss_id in self.config:
                        boss_spec = self.config[boss_id]
                        # Jefe aparece centrado arriba
                        self.boss = TankEntity(boss_spec, start_x=13, start_y=1)
                        self.boss_spawned = True

    def jugador_dispara(self):
        if self.player and self.player.hp > 0:
            bala = Proyectil(
                x     = self.player.x + (len(self.player.matrix[0]) // 2), 
                y     = self.player.y - 1,
                dy    = -1,
                owner = "PLAYER",
                color = "YELLOW"
            )
            self.projectiles.append(bala)

    def _overlap(self, x, y, matrix, ignore_entity=None):
        """ Verifica que un tanque no se monte encima de otro """
        cols = len(matrix[0])
        rows = len(matrix)
        
        entidades_a_revisar = self.enemies[:]
        if self.boss: entidades_a_revisar.append(self.boss)
        if self.player: entidades_a_revisar.append(self.player)

        for e in entidades_a_revisar:
            if e == ignore_entity:
                continue
            e_cols = len(e.matrix[0])
            e_rows = len(e.matrix)
            # Detección simple de rectángulos superpuestos
            if (x < e.x + e_cols and x + cols > e.x and 
                y < e.y + e_rows and y + rows > e.y):
                return True
        return False

    def update(self):
        self.check_transitions()

        # MANEJO DE LA ADVERTENCIA DEL JEFE
        if self.game_state == "BOSS_WARNING":
            self.warning_timer -= 1
            if self.warning_timer <= 0:
                self.game_state = "BOSS_PHASE"
                self.spawn_boss(self.event_spec_temp)
            return # Pausamos el resto de la lógica mientras está el cartel

        if self.game_state == "NORMAL":
            # Martillo: Máximo 3 veces
            if not self.hammer_spawned and self.hammer_spawn_count < self.hammer_max_spawns and random.random() < 0.03: 
                self.hammer_spawned = True
                self.hammer_spawn_count += 1

            # Mantener siempre 5 enemigos en pantalla
            if self.enemy_spec_pending and len(self.enemies) < 5:
                self.enemy_spawn_timer += 1
                if self.enemy_spawn_timer >= self.enemy_spawn_rate:
                    self.enemy_spawn_timer = 0
                    
                    # Intenta buscar una posición donde no se superponga
                    for _ in range(10):
                        px = random.randint(0, GRID_COLS - len(self.enemy_spec_pending['matrix'][0]))
                        py = random.randint(1, 5)
                        if not self._overlap(px, py, self.enemy_spec_pending['matrix']):
                            self.enemies.append(TankEntity(self.enemy_spec_pending, px, py))
                            break

            # Movimiento lateral aleatorio y disparo de los enemigos
            self.enemy_move_timer += 1
            if self.enemy_move_timer >= self.enemy_move_rate:
                self.enemy_move_timer = 0
                for enemy in self.enemies:
                    dx = random.choice([-1, 0, 1])
                    if dx != 0:
                        nueva_x = enemy.x + dx
                        cols_enemy = len(enemy.matrix[0])
                        if 0 <= nueva_x <= GRID_COLS - cols_enemy:
                            if not self._overlap(nueva_x, enemy.y, enemy.matrix, ignore_entity=enemy):
                                enemy.x = nueva_x

            # Enemigos más agresivos (6% de disparar)
            for enemy in self.enemies:
                if random.random() < 0.06:
                    bala_enemy = Proyectil(
                        x     = enemy.x + (len(enemy.matrix[0]) // 2),
                        y     = enemy.y + len(enemy.matrix),
                        dy    = +1,
                        owner = "ENEMY",
                        color = "ORANGE"
                    )
                    self.projectiles.append(bala_enemy)
                
        elif self.game_state == "BOSS_PHASE":
            # Movimiento agresivo del Boss: a los lados y hacia adelante aleatoriamente
            self.boss_move_timer += 1
            if self.boss_move_timer >= self.boss_move_rate:
                self.boss_move_timer = 0
                if self.boss and self.boss.hp > 0:
                    dx = random.choice([-1, 0, 1])
                    # Probabilidad de avanzar hacia abajo (pero limitando hasta la mitad del mapa)
                    dy = random.choice([0, 0, 1]) 
                    
                    nx = self.boss.x + dx
                    ny = self.boss.y + dy
                    
                    cols_boss = len(self.boss.matrix[0])
                    
                    if 0 <= nx <= GRID_COLS - cols_boss and ny <= GRID_ROWS // 2:
                        if not self._overlap(nx, ny, self.boss.matrix, ignore_entity=self.boss):
                            self.boss.x = nx
                            self.boss.y = ny

            # Disparo agresivo del Boss (15%)
            if self.boss and self.boss.hp > 0 and random.random() < 0.15:
                bala_boss = Proyectil(
                    x     = self.boss.x + (len(self.boss.matrix[0]) // 2),
                    y     = self.boss.y + len(self.boss.matrix),
                    dy    = +1,
                    owner = "BOSS",
                    color = "RED"
                )
                self.projectiles.append(bala_boss)

        if self.hammer_spawned and self.player and self.player.hp < self.player.max_hp:
            self.player.heal(self.hammer_heal_points)
            self.hammer_spawned = False

        # --- GESTION DE BALAS Y COLISIONES ---
        balas_a_eliminar = []

        # 1. Colisión de balas entre sí (cancelación en la misma trayectoria)
        for i in range(len(self.projectiles)):
            for j in range(i + 1, len(self.projectiles)):
                b1 = self.projectiles[i]
                b2 = self.projectiles[j]
                if b1.owner != b2.owner and b1.x == b2.x:
                    # Si están muy cerca en el eje Y se contrarrestan
                    if abs(b1.y - b2.y) <= 1:
                        if b1 not in balas_a_eliminar: balas_a_eliminar.append(b1)
                        if b2 not in balas_a_eliminar: balas_a_eliminar.append(b2)

        # 2. Movimiento y colisión con entidades
        for bala in self.projectiles:
            if bala in balas_a_eliminar: 
                continue
                
            bala.mover()

            if bala.fuera_del_tablero():
                if bala not in balas_a_eliminar: balas_a_eliminar.append(bala)
                continue

            impacto = False

            if bala.owner == "PLAYER":
                for enemy in self.enemies[:]:
                    # Impacto abarca el rectángulo de la matriz del enemigo
                    if (enemy.x <= bala.x < enemy.x + len(enemy.matrix[0]) and
                            enemy.y <= bala.y < enemy.y + len(enemy.matrix)):
                        enemy.take_damage(1)
                        if enemy.hp <= 0:
                            self.enemies.remove(enemy)
                            self.score += 100   # Ahora da 100 puntos (necesitas 10 para el boss)
                        impacto = True
                        break

                if not impacto and self.boss and self.boss.hp > 0:
                    if (self.boss.x <= bala.x < self.boss.x + len(self.boss.matrix[0]) and
                            self.boss.y <= bala.y < self.boss.y + len(self.boss.matrix)):
                        self.boss.take_damage(1)
                        impacto = True

            elif (bala.owner == "ENEMY" or bala.owner == "BOSS") and self.player and self.player.hp > 0:
                # Impacto en cualquier parte del cuerpo del jugador
                if (self.player.x <= bala.x < self.player.x + len(self.player.matrix[0]) and
                        self.player.y <= bala.y < self.player.y + len(self.player.matrix)):
                    self.player.take_damage(1)
                    impacto = True

            if impacto:
                if bala not in balas_a_eliminar: balas_a_eliminar.append(bala)

        for bala in balas_a_eliminar:
            if bala in self.projectiles:
                self.projectiles.remove(bala)


class InterfazGraficaTanks(object):
    def __init__(self, root, runtime):
        self.root      = root
        self.runtime   = runtime
        self.game_over = False

        self.root.title("Brick Tanks")
        self.root.resizable(False, False)
        self.root.configure(bg="#222222")

        # Layout: Marco izquierdo para el juego, Marco derecho para HUD
        main_frame = tk.Frame(self.root, bg="black")
        main_frame.pack(side=tk.LEFT, padx=5, pady=5)

        self.canvas = tk.Canvas(
            main_frame,
            width  = GRID_COLS * CELL_SIZE,
            height = GRID_ROWS * CELL_SIZE,
            bg     = "black",
            highlightthickness=0
        )
        self.canvas.pack()

        # HUD Lateral Derecho
        side_frame = tk.Frame(self.root, bg="#222222", width=200)
        side_frame.pack(side=tk.RIGHT, fill=tk.Y, padx=15, pady=20)

        # Instrucciones de controles
        tk.Label(side_frame, text="CONTROLES", fg="yellow", bg="#222222", 
                 font=("Courier", 14, "bold")).pack(pady=(0, 5))
        tk.Label(side_frame, text="↑ ↓ ← → : Mover", fg="white", bg="#222222", 
                 font=("Courier", 10)).pack()
        tk.Label(side_frame, text="ESPACIO : Disparar", fg="white", bg="#222222", 
                 font=("Courier", 10)).pack(pady=(0, 20))

        # Puntuación
        self.lbl_score = tk.Label(side_frame, text="Puntos:\n0", fg="cyan", bg="#222222",
                                  font=("Courier", 16, "bold"))
        self.lbl_score.pack(pady=10)

        # Vida Jugador
        self.lbl_hp = tk.Label(side_frame, text="Vida Jugador:\n-", fg="green", bg="#222222",
                               font=("Courier", 12, "bold"))
        self.lbl_hp.pack(pady=10)

        # Vida Jefe Final (Oculto inicialmente)
        self.lbl_boss_hp = tk.Label(side_frame, text="", fg="red", bg="#222222",
                                    font=("Courier", 12, "bold"))
        self.lbl_boss_hp.pack(pady=30)

        self.root.bind("<Left>",  lambda e: self._mover(-1, 0))
        self.root.bind("<Right>", lambda e: self._mover(+1, 0))
        self.root.bind("<Up>",    lambda e: self._mover(0, -1))
        self.root.bind("<Down>",  lambda e: self._mover(0, +1))
        self.root.bind("<space>", lambda e: self.runtime.jugador_dispara())

        self._game_loop()

    def _mover(self, dx, dy):
        p = self.runtime.player
        if p and not self.game_over and self.runtime.game_state != "BOSS_WARNING":
            nx = p.x + dx
            ny = p.y + dy
            cols = len(p.matrix[0])
            filas = len(p.matrix)
            if 0 <= nx <= GRID_COLS - cols and 0 <= ny <= GRID_ROWS - filas:
                if not self.runtime._overlap(nx, ny, p.matrix, ignore_entity=p):
                    p.x = nx
                    p.y = ny

    def _game_loop(self):
        if self.game_over:
            return

        self.runtime.update()
        self._actualizar_hud()

        if self.runtime.boss and self.runtime.boss.hp <= 0:
            self._dibujar()
            tkMessageBox.showinfo("¡VICTORIA!", "¡Derrotaste al Boss!\nPuntos: %d" % self.runtime.score)
            self.game_over = True
            return

        if self.runtime.player and self.runtime.player.hp <= 0:
            self._dibujar()
            tkMessageBox.showinfo("GAME OVER", "Tu tanque fue destruido.\nPuntos: %d" % self.runtime.score)
            self.game_over = True
            return

        self._dibujar()
        self.root.after(TICK_MS, self._game_loop)

    def _actualizar_hud(self):
        hp = self.runtime.player.hp if self.runtime.player else 0
        self.lbl_score.config(text="Puntos:\n%d" % self.runtime.score)
        
        # Color de vida dinámico
        color_hp = "green" if hp > 2 else "red"
        self.lbl_hp.config(text="Vida Jugador:\n%d" % hp, fg=color_hp)

        # Mostrar vida del jefe solo si está en pantalla
        if self.runtime.boss and self.runtime.game_state == "BOSS_PHASE":
            self.lbl_boss_hp.config(text="Vida Jefe:\n%d" % self.runtime.boss.hp)
        else:
            self.lbl_boss_hp.config(text="")

    def _dibujar(self):
        self.canvas.delete("all")

        # Texto de Advertencia del Jefe
        if self.runtime.game_state == "BOSS_WARNING":
            cx = (GRID_COLS * CELL_SIZE) // 2
            cy = (GRID_ROWS * CELL_SIZE) // 2
            self.canvas.create_text(cx, cy, text="¡EL JEFE FINAL\nSE ACERCA!", 
                                    fill="red", font=("Courier", 24, "bold"), justify=tk.CENTER)

        for enemy in self.runtime.enemies:
            self._dibujar_entidad(enemy)

        if self.runtime.boss and self.runtime.boss.hp > 0:
            self._dibujar_entidad(self.runtime.boss)

        if self.runtime.player and self.runtime.player.hp > 0:
            self._dibujar_entidad(self.runtime.player)

        for bala in self.runtime.projectiles:
            bx = bala.x * CELL_SIZE + CELL_SIZE // 4
            by = bala.y * CELL_SIZE + CELL_SIZE // 4
            self.canvas.create_oval(bx, by, bx + CELL_SIZE // 2, by + CELL_SIZE // 2,
                                    fill=bala.color, outline="white")

        if self.runtime.hammer_spawned:
            hx = (GRID_COLS // 2) * CELL_SIZE
            hy = (GRID_ROWS - 4)  * CELL_SIZE
            self.canvas.create_rectangle(hx, hy, hx + CELL_SIZE, hy + CELL_SIZE,
                                         fill="#FFD700", outline="#FFA500")
            self.canvas.create_text(hx + CELL_SIZE // 2, hy + CELL_SIZE // 2,
                                    text="H", fill="black",
                                    font=("Courier", int(CELL_SIZE * 0.7), "bold"))

    def _dibujar_entidad(self, entidad):
        color = entidad.color if entidad.color.upper() != "BLACK" else "BLUE"
        for fi, fila in enumerate(entidad.matrix):
            for ci, celda in enumerate(fila):
                if celda == 1:
                    x0 = (entidad.x + ci) * CELL_SIZE + 1
                    y0 = (entidad.y + fi) * CELL_SIZE + 1
                    self.canvas.create_rectangle(x0, y0, x0 + CELL_SIZE - 2, y0 + CELL_SIZE - 2,
                                                 fill=color, outline="gray")


if __name__ == "__main__":
    try:
        if len(sys.argv) > 1:
            json_path = sys.argv[1]
        else:
            json_path = "games/tanks.json" 
            
        with open(json_path, 'r') as f:
            game_config = json.load(f)
        
        runtime = BrickTanksRuntime(game_config)
        print("[RUNTIME] Motor logico inicializado.")

        root = tk.Tk()
        app  = InterfazGraficaTanks(root, runtime)
        root.mainloop()
        
    except Exception as e:
        print("Error critico en tiempo de ejecucion: " + str(e))