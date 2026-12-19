# -*- coding: utf-8 -*-
import json
import os

from scraper_3dm import get_3dm_guide_url, get_3dm_guide
from steam_api import get_url, data_update, games_instroduction

HERE = os.path.dirname(os.path.abspath(__file__))
DETAIL_FILE = os.path.join(HERE, "steam_details.json")


def get_guides(game_name):
    url = get_3dm_guide_url(game_name)
    if not url:
        return {"guide_zone_url": "", "guides": []}
    return {"guide_zone_url": url, "guides": get_3dm_guide(url)}


def get_steam_library(steam_id, api_key):
    try:
        games = data_update(get_url(steam_id, api_key), fallback=False)
    except Exception as e:
        # 不把带 API Key 的请求 URL 显示到界面上
        raise RuntimeError(f"Steam 接口请求失败（{type(e).__name__}），游戏库没有更新") from None
    if not games:
        return []

    # 点击“更新游戏库”时走原来的流程：逐个游戏联网抓 introduction 详情
    details = games_instroduction(games) or []
    if details:
        try:
            with open(DETAIL_FILE, "w", encoding="utf-8") as f:
                json.dump(details, f, ensure_ascii=False, indent=4)
        except Exception:
            pass

    detail_map = {str(d["appid"]): d for d in details}
    out = []
    for g in games:
        d = detail_map.get(str(g["appid"]))
        item = {
            "appid": str(g["appid"]),
            "name": g.get("name", ""),
            "playtime_minutes": g.get("playtime_forever", 0),
        }
        if d:
            item["name"] = d.get("name", item["name"])
            for key in ("header_image", "short_desc", "has_schinese",
                        "developers", "release_date"):
                if key in d:
                    item[key] = d[key]
        out.append(item)
    return out
