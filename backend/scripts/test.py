import requests

def ask_ai(prompt):
    """直接调用本地模型，无需终端操作"""
    response = requests.post("http://localhost:11434/api/chat", json={
        "model": "qwen3.5:0.8b",  # 或 qwen3:4b
        "messages": [{"role": "user", "content": prompt}],
        "stream": False
    })
    return response.json()["message"]["content"]

# 直接使用
answer = ask_ai("解释什么是机器学习")
print(answer)