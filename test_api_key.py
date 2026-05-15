#!/usr/bin/env python3
"""
API Key 可用性测试工具
支持: Anthropic (Claude), OpenAI, DeepSeek, SiliconFlow (硅基流动), Google Gemini, OpenRouter
用法: python test_api_key.py
"""

import json
import os
import sys
import urllib.request
import urllib.error
from datetime import datetime

# ============================================================
# 配置区域 - 你可以在这里直接填写 Key，或通过环境变量 / .env 文件传入
# ============================================================
PROVIDERS = {
    "anthropic": {
        "name": "Anthropic (Claude)",
        "base_url": "https://api.anthropic.com/v1/messages",
        "env_key": "ANTHROPIC_API_KEY",
        "headers_fn": lambda key: {
            "x-api-key": key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        },
        "body": json.dumps({
            "model": "claude-3-haiku-20240307",
            "max_tokens": 16,
            "messages": [{"role": "user", "content": "Hi"}],
        }),
        "method": "POST",
    },
    "openai": {
        "name": "OpenAI",
        "base_url": "https://api.openai.com/v1/chat/completions",
        "env_key": "OPENAI_API_KEY",
        "headers_fn": lambda key: {
            "Authorization": f"Bearer {key}",
            "Content-type": "application/json",
        },
        "body": json.dumps({
            "model": "gpt-3.5-turbo",
            "max_tokens": 16,
            "messages": [{"role": "user", "content": "Hi"}],
        }),
        "method": "POST",
    },
    "deepseek": {
        "name": "DeepSeek",
        "base_url": "https://api.deepseek.com/chat/completions",
        "env_key": "DEEPSEEK_API_KEY",
        "headers_fn": lambda key: {
            "Authorization": f"Bearer {key}",
            "Content-type": "application/json",
        },
        "body": json.dumps({
            "model": "deepseek-chat",
            "max_tokens": 16,
            "messages": [{"role": "user", "content": "Hi"}],
        }),
        "method": "POST",
    },
    "siliconflow": {
        "name": "SiliconFlow (硅基流动)",
        "base_url": "https://api.siliconflow.cn/v1/chat/completions",
        "env_key": "SILICONFLOW_API_KEY",
        "headers_fn": lambda key: {
            "Authorization": f"Bearer {key}",
            "Content-type": "application/json",
        },
        "body": json.dumps({
            "model": "deepseek-ai/DeepSeek-V2-Chat",
            "max_tokens": 16,
            "messages": [{"role": "user", "content": "Hi"}],
        }),
        "method": "POST",
    },
    "gemini": {
        "name": "Google Gemini",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/models/gemini-pro:generateContent",
        "env_key": "GEMINI_API_KEY",
        "headers_fn": lambda key: {
            "Content-type": "application/json",
        },
        "url_fn": lambda base, key: f"{base}?key={key}",
        "body": json.dumps({
            "contents": [{"parts": [{"text": "Hi"}]}],
        }),
        "method": "POST",
    },
    "openrouter": {
        "name": "OpenRouter",
        "base_url": "https://openrouter.ai/api/v1/chat/completions",
        "env_key": "OPENROUTER_API_KEY",
        "headers_fn": lambda key: {
            "Authorization": f"Bearer {key}",
            "Content-type": "application/json",
        },
        "body": json.dumps({
            "model": "openai/gpt-3.5-turbo",
            "max_tokens": 16,
            "messages": [{"role": "user", "content": "Hi"}],
        }),
        "method": "POST",
    },
}


def load_env_file():
    """尝试从 .env 文件加载环境变量"""
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if os.path.exists(env_path):
        with open(env_path, "r") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
        print(f"[INFO] 已加载 .env 文件: {env_path}\n")


def test_provider(provider_id: str, api_key: str) -> dict:
    """测试单个服务商的 API Key"""
    cfg = PROVIDERS[provider_id]
    name = cfg["name"]

    # 构建 URL
    url = cfg["base_url"]
    if "url_fn" in cfg:
        url = cfg["url_fn"](url, api_key)

    # 构建 Headers
    headers = cfg["headers_fn"](api_key)

    # 构建请求
    data = cfg["body"].encode("utf-8") if cfg["body"] else None
    req = urllib.request.Request(url, data=data, headers=headers, method=cfg["method"])

    result = {"provider": name, "status": "unknown", "message": ""}

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            status_code = resp.status
            body = resp.read().decode("utf-8", errors="replace")
            if 200 <= status_code < 300:
                result["status"] = "success"
                result["message"] = f"HTTP {status_code} - Key 有效，API 正常响应"
            else:
                result["status"] = "warning"
                result["message"] = f"HTTP {status_code} - 收到响应但非 2xx"
    except urllib.error.HTTPError as e:
        code = e.code
        try:
            err_body = e.read().decode("utf-8", errors="replace")
            err_json = json.loads(err_body)
            err_msg = err_json.get("error", {}).get("message", err_body[:200])
        except Exception:
            err_msg = str(e.reason)

        if code == 401:
            result["status"] = "failed"
            result["message"] = f"HTTP 401 - Key 无效或已过期: {err_msg}"
        elif code == 403:
            result["status"] = "failed"
            result["message"] = f"HTTP 403 - 权限不足: {err_msg}"
        elif code == 429:
            result["status"] = "warning"
            result["message"] = f"HTTP 429 - Key 有效但已触发速率限制: {err_msg}"
        else:
            result["status"] = "failed"
            result["message"] = f"HTTP {code} - {err_msg}"
    except urllib.error.URLError as e:
        result["status"] = "error"
        result["message"] = f"网络错误 - 无法连接: {e.reason}"
    except Exception as e:
        result["status"] = "error"
        result["message"] = f"未知错误: {str(e)}"

    return result


def print_result(result: dict):
    """打印测试结果"""
    icons = {
        "success": "\033[32m[PASS]\033[0m",
        "failed": "\033[31m[FAIL]\033[0m",
        "warning": "\033[33m[WARN]\033[0m",
        "error": "\033[31m[ERR ]\033[0m",
        "skip": "\033[90m[SKIP]\033[0m",
    }
    icon = icons.get(result["status"], "[????]")
    print(f"  {icon} {result['provider']}")
    print(f"        {result['message']}")
    print()


def interactive_mode():
    """交互式选择测试"""
    print("=" * 60)
    print("       API Key 可用性测试工具")
    print(f"       {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    print()
    print("支持的服务商:")
    print("-" * 40)
    ids = list(PROVIDERS.keys())
    for i, pid in enumerate(ids, 1):
        print(f"  {i}. {PROVIDERS[pid]['name']}")
    print(f"  {len(ids) + 1}. 测试全部 (从环境变量/.env 读取)")
    print(f"  0. 退出")
    print("-" * 40)

    while True:
        try:
            choice = input("\n请选择 (输入编号): ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n再见!")
            sys.exit(0)

        if choice == "0":
            print("再见!")
            sys.exit(0)

        if choice == str(len(ids) + 1):
            # 测试全部
            print("\n" + "=" * 60)
            print("  批量测试 - 从环境变量读取 Key")
            print("=" * 60 + "\n")
            found_any = False
            for pid in ids:
                env_key = PROVIDERS[pid]["env_key"]
                api_key = os.environ.get(env_key, "")
                if api_key:
                    found_any = True
                    result = test_provider(pid, api_key)
                    print_result(result)
                else:
                    print_result({
                        "provider": PROVIDERS[pid]["name"],
                        "status": "skip",
                        "message": f"未设置环境变量 {env_key}",
                    })
            if not found_any:
                print("  [提示] 没有找到任何 Key。请在 .env 文件中设置，或导出环境变量。")
            break

        try:
            idx = int(choice) - 1
            if 0 <= idx < len(ids):
                pid = ids[idx]
                env_key = PROVIDERS[pid]["env_key"]
                api_key = os.environ.get(env_key, "")

                if not api_key:
                    try:
                        api_key = input(f"请输入 {PROVIDERS[pid]['name']} 的 API Key: ").strip()
                    except (EOFError, KeyboardInterrupt):
                        print("\n再见!")
                        sys.exit(0)

                if not api_key:
                    print("  Key 为空，跳过。")
                    continue

                print(f"\n正在测试 {PROVIDERS[pid]['name']}...\n")
                result = test_provider(pid, api_key)
                print_result(result)
                break
            else:
                print("  无效选择，请重试。")
        except ValueError:
            print("  请输入数字。")


def cli_mode():
    """命令行参数模式: python test_api_key.py <provider> <key>"""
    provider_id = sys.argv[1].lower()
    api_key = sys.argv[2]

    if provider_id not in PROVIDERS:
        print(f"[错误] 未知服务商: {provider_id}")
        print(f"支持: {', '.join(PROVIDERS.keys())}")
        sys.exit(1)

    print(f"\n正在测试 {PROVIDERS[provider_id]['name']}...\n")
    result = test_provider(provider_id, api_key)
    print_result(result)
    sys.exit(0 if result["status"] == "success" else 1)


if __name__ == "__main__":
    load_env_file()

    if len(sys.argv) >= 3:
        cli_mode()
    else:
        interactive_mode()
