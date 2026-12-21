# Cómo se crea el EXE

Este proyecto **no usa PyInstaller** (ni UPX). El ejecutable se arma con un
**launcher en C#** que lleva el código Python **embebido como recurso**, y se
compila con el `csc.exe` del **.NET Framework** que ya viene en Windows.

La idea: el EXE no incluye el intérprete de Python ni las librerías externas;
al abrirse extrae el `.py` a `%TEMP%` y lo ejecuta con el Python instalado en el
equipo (`pythonw.exe` / `python.exe` del `PATH`).

---

## Archivos implicados

| Archivo | Rol |
| --- | --- |
| `web_quitar_sobrantes.py` | Lógica + GUI. Se embebe dentro del EXE. |
| `WebQuitarSobrantesLauncher.cs` | Launcher C# (extrae y lanza el `.py`). |
| `web_quitar_sobrantes.ico` | Icono del EXE (opcional). |
| `compilar-exe.bat` | Script de compilación (doble clic). |
| `web_quitar_sobrantes.exe` | Resultado final. |

---

## Requisitos

- Windows con **.NET Framework 4.x** (incluye `csc.exe`).
  - `C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe`
  - `C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe`
- **Python 3** en el `PATH` (necesario para *ejecutar* el EXE, no para compilarlo).
- Las dependencias del `web_quitar_sobrantes.py` instaladas
  (`pip install -r requirements.txt`).

---

## Cómo funciona el launcher

`WebQuitarSobrantesLauncher.cs` hace, en orden:

1. Genera una ruta temporal única: `%TEMP%\web_quitar_sobrantes_<GUID>.py`.
2. **Extrae** el recurso embebido `web_quitar_sobrantes.py` a ese archivo.
3. Busca `pythonw.exe` y, si no existe, `python.exe` recorriendo el `PATH`.
4. Lanza Python con el script y `WorkingDirectory` = carpeta del EXE.
5. Define la variable de entorno `WEB_QUITAR_SOBRANTES_DIR` con la carpeta del
   EXE, para que la app encuentre `removal_rules.json` y `settings.json`
   a su lado (no en `%TEMP%`).
6. Espera a que termine y borra el `.py` temporal.

Como es una app de GUI se marca `[STAThread]` y `CreateNoWindow = true`.
El `Main` devuelve `0`/`1` y muestra un `MessageBox` si algo falla.

### Metadatos de versión

Van como atributos de ensamblado al inicio del `.cs`:

```csharp
[assembly: AssemblyTitle("Web - Quitar sobrantes")]
[assembly: AssemblyDescription("...")]
[assembly: AssemblyCompany("Gerardo.Castro.Mtz")]
[assembly: AssemblyProduct("Web - Quitar sobrantes")]
[assembly: AssemblyCopyright("Gerardo.Castro.Mtz")]
[assembly: AssemblyVersion("1.0.0.0")]
[assembly: AssemblyFileVersion("1.0.0.0")]
```

---

## Comando de compilación

```bat
csc /nologo /target:winexe /platform:anycpu /optimize+ ^
    /win32icon:web_quitar_sobrantes.ico ^
    /out:web_quitar_sobrantes.exe ^
    /reference:System.dll /reference:System.Drawing.dll /reference:System.Windows.Forms.dll ^
    /resource:web_quitar_sobrantes.py,web_quitar_sobrantes.py ^
    WebQuitarSobrantesLauncher.cs
```

Claves de cada opción:

- `/target:winexe` — app de ventanas (sin consola de fondo).
- `/platform:anycpu` y `/optimize+` — AnyCPU optimizado.
- `/win32icon` — icono del EXE.
- `/resource:archivo,ID` — **embebe** el `.py` con el nombre lógico
  `web_quitar_sobrantes.py` (debe coincidir con `ResourceName` del launcher).
- `/reference:System.Windows.Forms.dll` — para el `MessageBox`.
- `/out` — nombre del ejecutable.

El `.bat` incluye el comando, detecta `csc.exe` y el `.ico`, y hace `pause`
al terminar para ver el resultado.

---

## Pasos para recompilar

1. Cerrar la app si está abierta (bloquea el `.exe`).
2. Doble clic en `compilar-exe.bat` (o ejecutar el comando de arriba).
3. Comprobar que aparece `web_quitar_sobrantes.exe` actualizado.

---

## Notas

- **Cerrar la app antes de compilar**: Windows no sobrescribe un `.exe` en uso.
- El `.py` va embebido: si cambias el código, **hay que recompilar** para que el
  EXE lo refleje.
- El EXE **no** incluye Python ni librerías; dependen del equipo.
- Los archivos `removal_rules.json` y `settings.json` se leen de la **carpeta del
  EXE** (gracias a `WEB_QUITAR_SOBRANTES_DIR`), no de `%TEMP%`.
