# scraper_3dm.py
import json
from bs4 import BeautifulSoup
import time
import requests
import urllib.parse
from config import headers,filename_games,filename_guide


class RateLimitError(Exception):
    pass


def get_3dm_guide_url(game_name):
    #借用3dm搜索返回url
    encoded_cn = urllib.parse.quote(game_name)
    url = f"https://so.3dmgame.com/?keyword={encoded_cn}&type=1"
    try:
        response = requests.get(url,headers=headers,timeout = 10)
        if "搜索太过频繁" in response.text or len(response.content) < 500:
            raise RateLimitError()
        soup = BeautifulSoup(response.content, "html.parser")
        result_box = soup.find("ul", {"class": "info"})
        if result_box:
            url_return = result_box.find("a")
            ans = url_return.get("href")
            return ans
        else:
            print("搜索失败！")
            return None
    except RateLimitError:
        raise
    except Exception as e:
        print("搜索失败！")
        return None


def get_3dm_guide(url):
    guide = []
    try:
        response = requests.get(url,headers=headers,timeout = 30)
        soup = BeautifulSoup(response.content, "html.parser")
        guide_urls = soup.find_all("a")
        for guide_url in guide_urls:
            link = guide_url.get("href")
            title = guide_url.text.strip()

            if not link or not title:
                continue
            if "/gl/" in link:
                if not any(item["url"] == link for item in guide):
                    if not any(el in title for el in ["攻略", "图文", "主线", "全收集", "大全", "指南","支线","任务","流程","线","第","章","回"]):
                        continue
                    if any(el in title for el in ["导读", "查看完整版", "手游", "首页", "更多", "合集", "专题"]):
                        continue
                    else:
                        guide.append({
                            "title": title,
                            "url": link
                        })

    except Exception as e:
        print("抓取失败......")

    return guide



#整合并调用get_3dm_guide_url、get_3dm_guide
def scraper():
    ret = {}
    with open(filename_games, "r",encoding = "utf-8") as f:
        games = json.load(f)
        if games:
            for game in games:
                url = get_3dm_guide_url(game["name"])
                ret[game["name"]] = get_3dm_guide(url)
        else:
            ##尝试读取steam库的游戏数据并写入filename_games
            print("无法读取本地游戏数据，请尝试获取")
    with open(filename_guide,"w",encoding="utf-8") as f:
        json.dump(ret,f,ensure_ascii=False,indent=4)
    return ret


# ##test
# if __name__ == "__main__":
#     url = get_3dm_guide_url("Metro 2033 Redux")
#     print(url)
#     guide = get_3dm_guide(url)
#     for item in guide:
#         print(f"{item['title']}  链接:{item['url']}")
