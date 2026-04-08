# packs/plugins/weather.py
# 天气查询函数包 —— 使用免费的 Open-Meteo API，无需 API Key
#
# 包含 3 个函数，演示：
#   1. 独立工具函数（get_weather）
#   2. 依赖其他函数的组合函数（weather_report）
#   3. 多次调用同一函数的聚合函数（compare_weather）

from functionz.core.framework import func
import json


# ──────────────────────────────────────────────
# 函数 1：基础天气查询（独立函数，无依赖）
# ──────────────────────────────────────────────
@func.register_function(
    metadata={
        "name": "get_weather",
        "description": "查询指定城市的当前天气信息，包括温度、湿度、风速、天气状况等。支持中文和英文城市名。"
    },
    imports=["requests"]
)
def get_weather(city: str) -> str:
    """
    查询城市天气。

    Args:
        city: 城市名称，如 "北京"、"上海"、"Tokyo"

    Returns:
        str: 天气信息的描述
    """
    import requests

    # WMO 天气码 → 中文描述（必须放在函数内部，exec() 只存 def 之后的代码）
    WMO_CODES = {
        0: "晴", 1: "大部晴", 2: "多云", 3: "阴",
        45: "雾", 48: "冻雾",
        51: "小毛毛雨", 53: "毛毛雨", 55: "大毛毛雨",
        61: "小雨", 63: "中雨", 65: "大雨",
        71: "小雪", 73: "中雪", 75: "大雪",
        80: "阵雨", 81: "中阵雨", 82: "大阵雨",
        95: "雷暴", 96: "冰雹雷暴", 99: "大冰雹雷暴",
    }

    # 第一步：地理编码，把城市名转成经纬度
    try:
        geo_url = "https://geocoding-api.open-meteo.com/v1/search"
        geo_resp = requests.get(geo_url, params={
            "name": city, "count": 1, "language": "zh"
        }, timeout=10)
        geo_resp.raise_for_status()
        geo_data = geo_resp.json()

        results = geo_data.get("results")
        if not results:
            return f"未找到城市：{city}"

        location = results[0]
        lat = location["latitude"]
        lon = location["longitude"]
        display_name = location.get("name", city)
        country = location.get("country", "")
    except requests.exceptions.RequestException as e:
        return f"地理编码请求失败：{e}"

    # 第二步：用经纬度查询天气
    try:
        weather_url = "https://api.open-meteo.com/v1/forecast"
        weather_resp = requests.get(weather_url, params={
            "latitude": lat,
            "longitude": lon,
            "current": "temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m,wind_direction_10m,surface_pressure",
            "timezone": "auto",
        }, timeout=10)
        weather_resp.raise_for_status()
        data = weather_resp.json()
    except requests.exceptions.RequestException as e:
        return f"天气查询请求失败：{e}"

    # 第三步：解析并格式化结果
    current = data.get("current", {})
    temp = current.get("temperature_2m", "N/A")
    feels_like = current.get("apparent_temperature", "N/A")
    humidity = current.get("relative_humidity_2m", "N/A")
    wind_speed = current.get("wind_speed_10m", "N/A")
    wind_dir = current.get("wind_direction_10m", "N/A")
    pressure = current.get("surface_pressure", "N/A")
    wmo_code = current.get("weather_code", -1)
    weather_desc = WMO_CODES.get(wmo_code, f"未知（代码 {wmo_code}）")

    # 风向角度转方位
    directions = ["北", "东北", "东", "东南", "南", "西南", "西", "西北"]
    if isinstance(wind_dir, (int, float)):
        wind_label = directions[int((wind_dir + 22.5) / 45) % 8]
    else:
        wind_label = "N/A"

    return (
        f"{display_name}（{country}）\n"
        f"天气：{weather_desc}\n"
        f"温度：{temp}°C（体感 {feels_like}°C）\n"
        f"湿度：{humidity}%\n"
        f"风速：{wind_speed} km/h，{wind_label}风\n"
        f"气压：{pressure} hPa"
    )


# ──────────────────────────────────────────────
# 函数 2：天气简报（组合函数，依赖 get_weather + gpt_call）
# ──────────────────────────────────────────────
@func.register_function(
    metadata={
        "name": "weather_report",
        "description": "生成一份天气简报，包含当前天气和穿衣建议。"
    },
    dependencies=["get_weather", "gpt_call"]
)
def weather_report(city: str) -> str:
    """
    生成天气简报（含穿衣建议）。

    Args:
        city: 城市名称

    Returns:
        str: 天气简报和穿衣建议
    """
    # get_weather 通过 _resolve_dependencies 注入到 local_scope
    weather_info = get_weather(city)

    if "失败" in weather_info or "未找到" in weather_info:
        return weather_info

    # gpt_call 同样通过依赖注入可用
    prompt = (
        f"根据以下天气信息，给出简短的穿衣建议和出行提示（3句话以内）：\n\n"
        f"{weather_info}\n\n"
        f"用中文回复，语气轻松友好。"
    )
    suggestion = gpt_call(prompt)

    return f"{weather_info}\n\n穿衣建议：\n{suggestion}"


# ──────────────────────────────────────────────
# 函数 3：多城市天气对比（多次调用 get_weather）
# ──────────────────────────────────────────────
@func.register_function(
    metadata={
        "name": "compare_weather",
        "description": "对比多个城市的天气情况。输入逗号分隔的城市名，返回对比结果。"
    },
    dependencies=["get_weather"]
)
def compare_weather(cities: str) -> str:
    """
    对比多个城市的天气。

    Args:
        cities: 逗号分隔的城市名，如 "北京,上海,广州"

    Returns:
        str: 多城市天气对比
    """
    city_list = [c.strip() for c in cities.split(",") if c.strip()]

    if not city_list:
        return "请提供至少一个城市名称，多个城市用逗号分隔。"

    if len(city_list) > 5:
        return "最多支持对比 5 个城市。"

    results = []
    for city in city_list:
        weather_info = get_weather(city)
        results.append(f"--- {city} ---\n{weather_info}\n")

    return f"天气对比（{len(city_list)} 个城市）\n\n" + "\n".join(results)
