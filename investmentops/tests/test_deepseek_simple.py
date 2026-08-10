"""Test simple para verificar si DeepSeek funciona."""

from investmentops.ai_providers.deepseek_provider import DeepSeekAIProvider
from investmentops.config import load_config

print("=== Test simple de DeepSeek ===")

try:
    config = load_config()
    print(f"Configuración cargada correctamente")
    
    provider = DeepSeekAIProvider(config=config)
    print(f"Proveedor DeepSeek inicializado")
    
    print("\nEnviando solicitud simple a DeepSeek...")
    response = provider.complete("Hola, ¿funcionas? Responde brevemente.")
    
    print(f"\n✅ DeepSeek funcionó!")
    print(f"Respuesta: {response.content}")
    print(f"Modelo: {response.model}")
    print(f"Proveedor: {response.provider}")
    
except Exception as e:
    print(f"❌ Error: {type(e).__name__}: {e}")
    import traceback
    import sys
    traceback.print_exc(file=sys.stdout)
