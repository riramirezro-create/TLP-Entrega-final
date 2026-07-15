@echo off
REM --- Script definitivo para compilar y ejecutar juegos de BrickScript ---
cls

REM Verifica si se proporciono un nombre de juego.
if "%1"=="" (
    echo.
    echo  Uso: jugar [nombre_del_juego]
    echo  Ejemplos disponibles:
    echo    jugar snake
    echo    jugar snake_evolved
    echo    jugar tetris
    echo    jugar tetris_remake
    echo    jugar tanks
    echo.
    goto :eof
)

REM --- ASIGNACIÓN DE MOTOR INTELIGENTE ---
REM Por defecto, asumimos que el motor se llama igual que el juego (ej: "tanks")
set MOTOR=%1

REM Redirecciones para las versiones evolucionadas o modificadas que comparten motor
if "%1"=="snake_evolved" set MOTOR=snake
if "%1"=="tetris_remake" set MOTOR=tetris

REM --- FASE 1: COMPILACION ---
echo Compilando el juego "%1" usando el motor "%MOTOR%"...
echo ------------------------------------------------------------

REM Ejecuta el compilador de Python 2.7 correspondiente
C:\Python27\python.exe .\compiler_%MOTOR%.py .\games\%1.brick

REM Verifica si la compilacion fallo.
if errorlevel 1 (
    echo.
    echo !!! Ocurrio un error durante la compilacion. !!!
    echo Revisa los mensajes de error de arriba.
    pause
    goto :eof
)

echo.
echo Compilacion exitosa. Iniciando el juego...
echo ------------------------------------------------------------

REM --- FASE 2: EJECUCION ---
REM Ejecuta el runtime correspondiente leyendo el archivo .json en games/
C:\Python27\python.exe .\runtime_%MOTOR%.py .\games\%1.json

REM Fin del script.
echo.
echo El juego se ha cerrado. Presiona cualquier tecla para cerrar esta ventana.
pause