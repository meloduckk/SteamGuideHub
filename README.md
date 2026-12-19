Steam 游戏库（Tkinter 桌面版）
================================

一、简介
  仿 Steam 风格的游戏库界面：读取本地数据展示已拥有的 Steam 游戏，
  可看游戏详情、获取/更新 3DM 攻略、按当前 SteamID 重新获取游戏库。

二、运行
  1. 需要 Python 3，依赖：requests、beautifulsoup4、Pillow
       pip install requests beautifulsoup4 pillow
     本机也可直接用项目自带的虚拟环境：
       D:\PythonProject15\.venv\bin\python.exe gui.py
  2. 在项目目录执行：
       python gui.py

三、配置 SteamID 和 API Key
  点顶栏右上角「⚙ 配置」，填写：
    SteamID：Steam 个人资料链接 /profiles/ 后面的 17 位数字
             （配置窗口里有 steamid.io 查询链接）
    Steam Web API Key：在 https://steamcommunity.com/dev/apikey 用 Steam 账号免费申请
             （配置窗口里有链接）
  保存位置：C:\Users\<用户名>\AppData\Roaming\SteamLibrary\user_config.json
  配置存在用户目录下，不在项目里；每个用户 / 每台电脑各自填一次。
  不填也能启动、能看到本地数据、能获取单个游戏的攻略；
  只有「获取/更新游戏库」需要 SteamID + API Key。
  Steam 隐私设置里的「游戏详情」需要设为公开，否则拿不到游戏库。

四、界面功能
  - 左侧：搜索、筛选（全部 / 只看简中 / 吃灰游戏 / 按时长排序）、游戏列表。
  - 左下角「＋ 获取游戏库 / ＋ 更新游戏库」：
      点击后按钮锁定并 5 秒倒计时；请求 Steam 游戏列表并逐个抓游戏介绍详情；
      成功后覆写 ultimate_game_data.json 和 steam_details.json；
      失败会显示「获取游戏库失败：…」，旧数据保持不变。
  - 右侧绿色按钮「获取攻略 / 更新攻略」：
      点击后锁定并 5 秒倒计时，抓取该游戏的 3DM 攻略并写回 ultimate_game_data.json；
      已有攻略后按钮变为「更新攻略」，旁边出现可点击的「查看攻略（N）」。
      3DM 限流会提示稍后再试；没搜到会提示「没搜到这个游戏的攻略」。

五、文件说明
  gui.py                   Tkinter 界面（界面与交互逻辑）
  backend.py               界面调用的接口：get_guides / get_steam_library
  steam_api.py             Steam 接口：get_url / data_update / games_instroduction
  scraper_3dm.py           3DM 攻略抓取：get_3dm_guide_url / get_3dm_guide / RateLimitError
  config.py                请求头、数据文件名（API Key 不硬编码，可读环境变量 STEAM_API_KEY）
  ultimate_game_data.json  界面直接读取的数据（游戏列表、详情、攻略）
  steam_details.json       游戏详情缓存（封面、简介、简中、开发商、发售日期等）
  my_games.json            Steam 游戏列表缓存
  steam_raw_data.json      Steam GetOwnedGames 的原始返回

六、常见问题
  - 提示「未找到 ultimate_game_data.json」：点左下角「获取游戏库」。
  - 「更新游戏库」慢或失败：接口会重试 3 次（连接 5 秒 / 读取 15 秒），
    网络不通时会明确提示失败。
  - 攻略来自 3DM，请求太频繁可能被限流。
  - 项目里不包含任何 SteamID / API Key。
