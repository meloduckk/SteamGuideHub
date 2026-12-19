import os
import random

import requests
import json
import time
from config import headers,my_api_key,filename_games,filename_raw,filename_details


#通过用户id返回用户个人资料页面的url
def get_url(user_id,api_key):
    url = f"https://api.steampowered.com/IPlayerService/GetOwnedGames/v0001/?key={api_key}&steamid={user_id}&include_appinfo=1&format=json"
    return url

#访问url读取/更新本地游戏库数据,返回games列表
# fallback=True：请求失败时读本地 my_games.json 兜底（保留旧行为）
# fallback=False：请求失败直接抛异常（界面“更新游戏库”用，避免用旧数据冒充更新成功）
def data_update(url, fallback=True):
    games = []
    last_err = None
    for attempt in range(3):
        try:
            response = requests.get(url, headers=headers, timeout=(5, 15))
            data = response.json()
            games = data.get("response", {}).get("games", [])
            if not games:
                raise ValueError("api返回空数据")
            print(f"成功获取到{len(games)}个游戏")
            try:
                with open(filename_raw, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=4)

                with open(filename_games, "w", encoding="utf-8") as f:
                    json.dump(games, f, ensure_ascii=False, indent=4)

                print("数据已成功保存到本地：steam_raw_data.json 和 my_games.json")
            except Exception as e:
                print(f"数据保存失败:{e}")
            return games
        except Exception as e:
            last_err = e
            print(f"steam请求失败（第{attempt + 1}/3次）：{type(e).__name__}")
            if attempt < 2:
                time.sleep(1)

    print("steam网络波动，数据更新失败,尝试读取已存在的游戏数据")
    if not fallback:
        raise last_err
    # 旧文件存在则读取已保存信息
    if os.path.exists(filename_games):
        with open(filename_games, "r", encoding="utf-8") as f:
            games = json.load(f)
            print(f"成功从本地读取到{len(games)}个游戏")
            return games
    #不存在则报错
    else:
        print("未获取到存档，请重新尝试更新数据")
        return[]

#遍历获取所有库游戏的详细信息
def games_instroduction(games):
    detail = []
    for game in games:
        game_id = game["appid"]
        url_store = f"https://store.steampowered.com/api/appdetails?appids={game_id}&l=schinese"
        sec_data = None
        # 请求超时/断线时重试一次；原 timeout 3 秒太短，改为 8 秒
        for attempt in range(2):
            try:
                response = requests.get(url=url_store, headers=headers, timeout=8)
                data = response.json()
                sec_data = data.get(str(game_id))
                if sec_data is not None:
                    break
            except Exception:
                sec_data = None
            time.sleep(1)
        try:
            if sec_data and sec_data.get("success"):
                info = sec_data.get("data",{})

                #创建一个游戏数据字典
                game_dic = {
                    "appid": game_id,
                    "name": info.get("name",game["name"]),
                    "header_image": info.get("header_image"),
                    "developers": ", ".join(info.get("developers", [])),
                    "publishers": ", ".join(info.get("publishers", [])),
                    "release_date": info.get("release_date", {}).get("date", "未知"),
                    "genres": ", ".join([g["description"] for g in info.get("genres", [])]),
                    "short_desc": info.get("short_description", ""),
                    "has_schinese": "简体中文" in info.get("supported_languages", ""),
                    "has_tchinese": "繁体中文" in info.get("supported_languages", "")
                }
                detail.append(game_dic)
                print(f"{game_dic['name']}获取成功......")

            else:
                print(f"{game['name']}获取失败！")
        except Exception as e:
            print(f"获取游戏{game['name']}详细信息时发生错误，请重新尝试")
        time.sleep(random.randint(1,3))
    return detail

#保存detail数组
def save_to_file(data, filename):
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)
    print(f"数据已保存至 {filename}")
