# 🚀 Instalación y ejecución del proyecto

Este proyecto está escrito en **Python** y requiere instalar las dependencias desde el archivo `requirements.txt`.  
A continuación se detallan los pasos para instalar el entorno en **Windows** y **macOS**.

---

## 📦 Requisitos previos
- Tener instalado **Python 3.9+**  
  - [Descargar Python](https://www.python.org/downloads/)  
- Tener instalado **pip** (se incluye en versiones recientes de Python).  
- Opcional: instalar **virtualenv** para crear entornos aislados.  

---

## ⚙️ Instalación en Windows

1. Abrir **PowerShell** o **CMD** en la carpeta del proyecto.
2. Crear y activar un entorno virtual (opcional pero recomendado):

   ```powershell
   python -m venv limpiezaentorno
   limpiezaentorno\Scripts\activate
   ```

3. Instalar las dependencias del proyecto:

   ```powershell
   pip install -r requirements.txt
   ```

4. Ejecutar el script principal:

   ```powershell
   python bdclear.py
   ```

---

## 🍏 Instalación en macOS

1. Abrir la **Terminal** en la carpeta del proyecto.
2. Crear y activar un entorno virtual (opcional pero recomendado):

   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```

3. Instalar las dependencias del proyecto:

   ```bash
   pip install -r requirements.txt
   ```

4. Ejecutar el script principal:

   ```bash
   python3 bdclear.py
   ```

---

## 🔄 Notas
- Si en macOS tienes problemas con permisos, agrega `sudo` antes del comando `pip install`.  
- Para salir del entorno virtual en cualquier sistema, usa:

  ```bash
  deactivate
  ```
