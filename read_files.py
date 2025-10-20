import os

def leer_repo_a_txt(ruta_repo, archivo_salida="contenido_repo.txt"):
    """
    Lee archivos solo de las carpetas: app-frontend/, services/ y copilot/
    Excluye archivos CSV, JSON y Parquet
    """
    
    # Carpetas específicas a leer
    carpetas_incluidas = ['app-frontend', 'services', 'copilot']
    
    # Extensiones a excluir
    extensiones_excluidas = {'.csv', '.json', '.parquet', '.parq','.md', '.ipynb', '.jsonl'}
    
    with open(archivo_salida, 'w', encoding='utf-8') as f_salida:
        
        for carpeta in carpetas_incluidas:
            ruta_carpeta = os.path.join(ruta_repo, carpeta)
            
            # Verificar si la carpeta existe
            if not os.path.exists(ruta_carpeta):
                print(f"⚠ Carpeta no encontrada: {carpeta}")
                continue
            
            print(f"\n📁 Procesando carpeta: {carpeta}")
            
            # Recorrer todos los directorios y archivos de esta carpeta
            for root, dirs, files in os.walk(ruta_carpeta):
                # Ignorar carpetas comunes
                dirs[:] = [d for d in dirs if d not in ['.git', '__pycache__', 'node_modules', '.venv', 'venv', 'dist', 'build']]
                
                for archivo in files:
                    # Obtener la extensión del archivo
                    _, extension = os.path.splitext(archivo)
                    
                    # Saltar si la extensión está en la lista de excluidas
                    if extension.lower() in extensiones_excluidas:
                        continue
                    
                    ruta_completa = os.path.join(root, archivo)
                    ruta_relativa = os.path.relpath(ruta_completa, ruta_repo)
                    
                    try:
                        # Escribir el encabezado con el path
                        f_salida.write(f"\n{'#' * 80}\n")
                        f_salida.write(f"# Archivo: {ruta_relativa}\n")
                        f_salida.write(f"# Path completo: {ruta_completa}\n")
                        f_salida.write(f"{'#' * 80}\n\n")
                        
                        # Leer y escribir el contenido del archivo
                        with open(ruta_completa, 'r', encoding='utf-8') as f_archivo:
                            contenido = f_archivo.read()
                            f_salida.write(contenido)
                            f_salida.write("\n\n")
                        
                        print(f"✓ Procesado: {ruta_relativa}")
                        
                    except UnicodeDecodeError:
                        f_salida.write("[Archivo binario - no se puede mostrar como texto]\n\n")
                        print(f"⚠ Omitido (binario): {ruta_relativa}")
                        
                    except Exception as e:
                        f_salida.write(f"[Error al leer archivo: {str(e)}]\n\n")
                        print(f"✗ Error: {ruta_relativa} - {str(e)}")
    
    print(f"\n✅ Proceso completado. Archivo guardado en: {archivo_salida}")

# Uso del programa
if __name__ == "__main__":
    ruta_repositorio = "."  # Directorio actual
    
    leer_repo_a_txt(ruta_repositorio, "contenido_repo.txt")