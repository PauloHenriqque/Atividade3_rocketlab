import google.generativeai as genai
import os

api_key = input("Cole sua chave aqui: ").strip()
genai.configure(api_key=api_key)

print("\nModelos disponíveis:")
for m in genai.list_models():
    if "generateContent" in m.supported_generation_methods:
        print(f"  {m.name}")