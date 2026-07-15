# -*- coding: utf-8 -*-
import sys
import json

class BrickCompiler(object):
    """
    Clase encargada del Análisis Léxico (Lexer) y Sintáctico (Parser).
    Toma el archivo de texto estructurado (.brick) y lo transforma en un 
    Árbol de Sintaxis Abstracta (AST) en formato .json, que luego es
    leído por el motor de juego (runtime.py).
    """
    def __init__(self):
        self.tokens = []
        self.current_token_idx = 0

    def tokenize(self, code):
        """ 
        [ANALIZADOR LÉXICO] Fragmenta el texto plano en tokens individuales válidos.
        """
        # [MODIFICACIÓN PARTE B - MEJORA DE ROBUSTEZ]: 
        # Antes de fragmentar, buscamos cualquier línea que tenga un comentario '#' 
        # y lo eliminamos. Esto nos permite documentar el archivo tanks.brick 
        # sin que el parser colapse intentando leer nuestras explicaciones.
        lines = code.splitlines()
        clean_lines = []
        for line in lines:
            if '#' in line:
                line = line.split('#')[0] # Nos quedamos solo con lo que está antes del '#'
            clean_lines.append(line)
        code = " ".join(clean_lines)

        # Reemplazamos saltos de línea por espacios para tener una cadena continua
        replaced = code.replace('\n', ' ').replace('\r', ' ')
        replaced = replaced.replace(',', ' , ')
        raw_tokens = replaced.split(' ')
        # Guardamos los tokens limpios (ignorando espacios en blanco extra)
        self.tokens = [t.strip() for t in raw_tokens if t.strip() != '']
        self.current_token_idx = 0

    def peek(self):
        """ Observa el token actual en la lista sin avanzar al siguiente """
        if self.current_token_idx < len(self.tokens):
            return self.tokens[self.current_token_idx]
        return None

    def consume(self, expected=None):
        """ 
        Lee el token actual, avanza el puntero de lectura y valida
        que coincida con la palabra que la gramática (BNF) espera encontrar.
        """
        tok = self.peek()
        if expected and tok != expected:
            raise SyntaxError("Error Sintactico: Se esperaba '%s' pero se encontro '%s'" % (expected, tok))
        self.current_token_idx += 1
        return tok

    def parse(self):
        """ 
        [ANALIZADOR SINTÁCTICO - RAÍZ] 
        Es el bucle principal. Lee el archivo token por token para clasificar bloques.
        """
        config = {}
        while self.peek() is not None:
            if self.peek() == "DEFINE":
                # Si encuentra "DEFINE", procesa un tanque o entidad física.
                shape_data = self.parse_shape_block()
                config[shape_data['id']] = shape_data
            elif self.peek() == "ON":
                # [MODIFICACIÓN PARTE B]: 
                # Si encuentra "ON", procesa un bloque de regla o evento (ej. cambio de fase)
                event_data = self.parse_event_block()
                config[event_data['id']] = event_data
            else:
                raise SyntaxError("Error de Estructura: Token inesperado fuera de bloque: '%s'" % self.peek())
        return config

    def parse_shape_block(self):
        """ 
        [ANALIZADOR SINTÁCTICO - BLOQUES FÍSICOS] 
        Extrae las propiedades físicas (color, vida, matriz) de un bloque DEFINE SHAPE.
        """
        self.consume("DEFINE")
        self.consume("SHAPE")
        shape_id = self.consume() 
        
        self.consume("TYPE")
        type_val = self.consume() 
        
        # [MODIFICACIÓN PARTE B]: 
        # Se amplía la lista permitida original ["PLAYER", "ENEMY"] agregando "BOSS".
        # [MODIFICACIÓN PARTE C]: Se valida también "BULLET" como tipo de entidad
        # de proyectil disparado por el jugador o por el BOSS.
        if type_val not in ["PLAYER", "ENEMY", "BOSS", "BULLET"]:
            raise ValueError("Error de Semantica: Tipo de entidad '%s' no reconocido." % type_val)
            
        self.consume("COLOR")
        color_val = self.consume()
        
        self.consume("HP")
        hp_val = int(self.consume()) 

        # ==========================================================================
        # [MODIFICACIÓN PARTE C - VELOCIDAD DE PROYECTIL]
        # Si el bloque define un BULLET, puede (opcionalmente) declarar su velocidad
        # de movimiento en cuadros de cuadrícula por tick usando la etiqueta SPEED.
        # Si no se declara, se asigna la velocidad por defecto (1 celda por tick).
        # Retrocompatibilidad: si no está la etiqueta SPEED el compilador no falla.
        # ==========================================================================
        speed_val = 1  # Valor por defecto (retrocompatibilidad)
        if self.peek() == "SPEED":
            self.consume("SPEED")
            speed_val = int(self.consume())

        # ==========================================================================
        # [MODIFICACIÓN PARTE C - DIRECCIÓN DE MOVIMIENTO]
        # Si el bloque define una entidad BULLET, puede declarar la palabra clave
        # MOVE seguida de FORWARD para indicar que viaja de abajo hacia arriba.
        # Si la entidad es ENEMY_BULLET puede usar MOVE BACKWARD (de arriba a abajo).
        # Retrocompatibilidad: bloques sin MOVE no fallan; se asigna "NONE".
        # Gramática BNF: <move_decl> ::= "MOVE" ("FORWARD" | "BACKWARD") | ε
        # ==========================================================================
        move_val = "NONE"  # Valor por defecto (retrocompatibilidad)
        if self.peek() == "MOVE":
            self.consume("MOVE")
            direction = self.consume()
            if direction not in ["FORWARD", "BACKWARD"]:
                raise SyntaxError("Error Semantico: Direccion de movimiento '%s' no reconocida. Use FORWARD o BACKWARD." % direction)
            move_val = direction

        # Extrae la matriz (unos y ceros) que dibuja la forma del tanque
        self.consume("MATRIX")
        matrix = [] 
        while self.peek() is not None and self.peek() != "END":
            row_str = self.consume()
            if row_str.endswith(','):
                row_str = row_str[:-1]
            elif self.peek() == ',':
                self.consume(',') 
            
            if row_str:
                matrix.append([int(char) for char in row_str])
        
        self.consume("END")
        
        # ==========================================================================
        # [MODIFICACIÓN PARTE C]: Se añaden los campos 'speed' y 'move' al AST
        # para que el runtime.py los pueda leer al instanciar proyectiles.
        # ==========================================================================
        return {
            "id": shape_id,
            "type": type_val,
            "color": color_val,
            "hp": hp_val,
            "speed": speed_val,
            "move": move_val,
            "matrix": matrix
        }

    def parse_event_block(self):
        """ 
        [ANALIZADOR SINTÁCTICO - EVENTOS Y TRANSICIONES] (Añadido para la Parte B)
        Parsea los bloques lógicos de condición, por ejemplo:
        ON TARGET_SCORE 1000 : SPAWN FINAL_BOSS END
        """
        self.consume("ON")
        trigger_type = self.consume("TARGET_SCORE")
        # Convierte el valor de puntaje (ej. 1000) a número entero
        score_target = int(self.consume())
        self.consume(":")
        
        actions = []
        # Ciclo para leer todas las instrucciones a ejecutar cuando se cumpla la condición
        while self.peek() is not None and self.peek() != "END":
            action = self.consume()
            if action == "SPAWN": # SPAWN indica que debe aparecer una entidad
                target_shape = self.consume() # Qué entidad va a aparecer (ej. FINAL_BOSS)
                actions.append({"action": action, "target": target_shape})
            else:
                raise SyntaxError("Accion de evento no reconocida: '%s'" % action)
        
        self.consume("END")
        
        # Retorna el diccionario del evento etiquetado como "type": "EVENT".
        # Esto permite que runtime.py lo procese como lógica y no intente dibujarlo.
        return {
            "id": "EVENT_" + trigger_type,
            "type": "EVENT", 
            "trigger": trigger_type,
            "score_target": score_target,
            "actions": actions
        }

def compile_file(filepath):
    """ 
    Función que orquesta todo: abre el archivo .brick, le pasa el código 
    al compilador y genera el archivo .json final que el profesor pide en su script.
    """
    with open(filepath, 'r') as f:
        content = f.read()
    
    compiler = BrickCompiler()
    compiler.tokenize(content)
    ast = compiler.parse() # 'ast' es el diccionario con toda la informacion
    
    # [MODIFICACIÓN PARTE B]: 
    # Generamos físicamente el archivo .json en la misma carpeta del .brick.
    # El archivo 'jugar.bat' necesita que este .json exista para arrancar el runtime.
    json_path = filepath.replace(".brick", ".json")
    with open(json_path, 'w') as jf:
        json.dump(ast, jf, indent=4)
        
    return ast

# ==============================================================================
# PUNTO DE ENTRADA DESDE LA TERMINAL (COMPATIBILIDAD CON jugar.bat)
# ==============================================================================
if __name__ == "__main__":
    # Si el script jugar.bat nos envía una ruta de archivo por consola...
    if len(sys.argv) > 1:
        file_to_compile = sys.argv[1]
        try:
            # Ejecutamos la compilación.
            compile_file(file_to_compile)
            print("[COMPILADOR] Compilacion exitosa. Archivo JSON generado correctamente.")
        except Exception as e:
            print("Error critico durante la compilacion: " + str(e))
            sys.exit(1)
    else:
        # Prevención de error si alguien lo abre dándole doble clic sin enviar archivo.
        print("Error: No se especifico ningun archivo .brick para compilar.")
        sys.exit(1)
