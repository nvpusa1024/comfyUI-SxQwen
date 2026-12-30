# -*- coding: utf-8 -*-
"""comfyUI-SxQwen · 节点 SxQwkuaibo —— 中文自然语言提示词预设节点。

仅依赖标准库，可在无 ComfyUI 的环境下单独导入测试。
"""

import json
import os
import random

PRESET_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "presets")

# 八大栏目（顺序即节点上的显示顺序，每行首项为“无”）
CATEGORY_ORDER = ["姿势", "场景", "服装", "拍摄镜头", "肤色", "风格", "镜头特写", "状态"]
CATEGORY_PREFIX = {
    "姿势": "poses",
    "场景": "scenes",
    "服装": "outfits",
    "拍摄镜头": "shots",
    "肤色": "skin",
    "风格": "styles",
    "镜头特写": "closeups",
    "状态": "states",
}

NONE_LABEL = "无"


def _load_category(prefix):
    """加载 presets 下属于该栏目的所有 JSON 分片（prefix.json 或 prefix_NN.json）。"""
    items, seen = [], set()
    try:
        names = sorted(n for n in os.listdir(PRESET_DIR) if n.endswith(".json"))
    except OSError:
        return items
    for name in names:
        stem = name[:-5]
        if stem != prefix and not stem.startswith(prefix + "_"):
            continue
        path = os.path.join(PRESET_DIR, name)
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError) as exc:
            print(f"[comfyUI-SxQwen] 预设文件加载失败 {name}: {exc}")
            continue
        if not isinstance(data, list):
            continue
        for entry in data:
            if not isinstance(entry, dict):
                continue
            label = str(entry.get("label", "")).strip()
            text = str(entry.get("text", "")).strip()
            if not label or not text or label in seen:
                continue
            seen.add(label)
            items.append({"label": label, "text": text})
    return items


PRESETS = {cat: _load_category(prefix) for cat, prefix in CATEGORY_PREFIX.items()}
LOOKUP = {cat: {it["label"]: it["text"] for it in items} for cat, items in PRESETS.items()}

for _cat in CATEGORY_ORDER:
    print(f"[comfyUI-SxQwen] 栏目「{_cat}」载入词条 {len(PRESETS[_cat])} 条")


class SxQwkuaibo:
    """SxQwen 中文提示词预设节点（Qwen-Image-2.1 适用）。"""

    CATEGORY = "SxQwen"
    FUNCTION = "run"
    RETURN_TYPES = ("STRING", "STRING")
    RETURN_NAMES = ("prompt", "选中项")

    _DECKS = {}  # 每个栏目一副洗好的“牌”，词条抽过一次就出堆，一轮抽完才重新洗牌

    @classmethod
    def INPUT_TYPES(cls):
        required = {
            "lora触发词": ("STRING", {
                "default": "",
                "multiline": True,
                "placeholder": "填写 lora 触发词（可多行），原样置顶输出",
            }),
        }
        for cat in CATEGORY_ORDER:
            labels = [NONE_LABEL] + [it["label"] for it in PRESETS[cat]]
            required[cat] = (labels, {"default": NONE_LABEL})
        required["组合模式"] = (["拼接模式", "完整段落模式"], {"default": "拼接模式"})
        required["随机提示词"] = (["无", "全部随机（不重复）", "重置随机记录"], {"default": "无"})
        required["人物人数"] = (["单人", "双人"], {"default": "单人"})
        return {"required": required}

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        # 每次都重新执行，保证“全部随机”每次队列都能抽出新组合
        return float("NaN")

    # ------------------------------------------------------------------
    # 随机（主题连贯版：先抽主题，再在主题内组合，避免“汉服配纽约”式乱搭）
    WIDE_SHOT_KEYWORDS = ("远景", "全景", "航拍", "顶视", "环境人像", "广角环境", "街头抓拍", "鱼眼", "移轴")
    # 这些词条与特定地点强绑定，主题没有姿势/状态池时用通用池要排除它们
    SCENE_LOCKED_KEYWORDS = ("草地", "沙滩", "雪", "雨", "溪", "水洼", "海", "天台", "山林", "巷", "车厢", "车里",
                             "戏台", "舞台", "稻田", "麦收", "果园", "浴缸", "泳池", "芦苇", "堤坝", "崖", "桥")
    GUFU_POSE_KEYWORDS = ("古典舞", "民族舞", "水袖", "抚琴", "团扇", "执笔", "油纸伞", "卧鱼", "探海", "射雁",
                          "云手", "圆场", "孔雀手", "秧歌", "腰鼓", "长鼓舞", "抖肩", "点灯笼", "拜年", "春联",
                          "磨墨", "铺纸", "盖章", "卷轴", "捻佛珠", "画扇", "题字", "敬茶", "倒踢", "紫金冠", "步摇")

    THEME_RULES = {
        "古风国韵": {
            "场景": ["园林", "月洞门", "曲廊", "古镇", "水乡", "雨巷", "四合院", "胡同", "祠堂", "寺庙", "道观", "灯笼老街", "徽州", "漓江", "梯田", "竹海", "西湖", "红墙", "长城", "黄山", "鸣沙山", "月牙泉", "梅园", "灶间", "瓦檐", "戏台", "荷塘", "湖心亭", "晒秋", "村落", "老巷口", "云雾茶山", "古窑"],
            "服装": ["汉服", "旗袍", "宫廷", "婚服", "神话", "仙侠", "古风", "戏曲", "敦煌", "云肩", "步摇", "香囊", "油纸伞", "点翠", "玉镯", "发簪", "汉元素", "马面", "袄裙", "褙子", "襦裙", "披帛", "璎珞", "藻井", "胡服", "骑射", "渔家", "素衣"],
            "风格": ["国风工笔", "新中式", "水墨", "工笔重彩"],
            "姿势": ["古典舞", "民族舞", "卧鱼", "探海", "射雁", "圆场", "云手", "下腰", "倒踢", "孔雀手", "抖肩", "长鼓", "秧歌", "腰鼓", "甩袖", "抚琴", "执笔", "盘膝", "正坐", "跪坐", "立姿持扇", "执伞回望", "发簪", "扑蝶"],
            "状态": ["披帛", "团扇", "佛珠", "磨墨", "铺纸", "盖章", "卷轴", "灯笼", "春联", "红包", "拜年", "敬茶", "点烟花", "点灯笼", "泡茶", "插花", "缝扣", "织毛", "宫绦", "步摇", "禁步"],
        },
        "都市摩登": {
            "场景": ["街口", "斑马线", "天桥", "步行街", "商业街", "商场", "扶梯", "地铁", "公交", "高铁", "机场", "咖啡馆", "奶茶店", "书店", "菜市场", "早餐铺", "大排档", "火锅店", "涂鸦墙", "操场", "图书馆", "天台", "城中村", "老巷口", "画室", "舞蹈教室", "琴房", "便利店"],
            "服装": ["职业", "休闲", "牛仔", "深V", "真空", "透视", "裸背", "皮衣", "风衣", "羽绒服", "毛衣", "卫衣", "衬衫", "西装", "礼宾", "警服", "护士", "空乘", "礼服", "运动", "瑜伽", "晨跑"],
            "风格": ["写实摄影", "电影感", "胶片颗粒", "港风", "日系清新", "日系胶片", "杂志大片", "时尚硬照", "黑白纪实", "街头抓拍", "极简留白", "莫兰迪", "文艺胶片", "柔焦朦胧", "高饱和浓烈"],
            "姿势": ["模特", "生活", "爵士", "街舞", "瑜伽", "骑行", "奔跑", "赶路", "生活·"],
            "状态": ["咖啡", "书", "擦", "叠衣", "晾衣", "系鞋带", "挽袖", "整理", "对镜"],
        },
        "自然旅途": {
            "场景": ["漓江", "梯田", "竹海", "黄山", "长城", "鸣沙山", "月牙泉", "青海湖", "茶卡", "稻城", "雪乡", "冰雕", "呼伦贝尔", "沙漠", "晒秋", "樱花大道", "银杏", "红枫", "梅园", "油菜花", "向日葵", "稻浪", "麦收", "果园", "山涧", "飞瀑", "云雾茶山", "芦苇", "湿地", "石林", "丹霞", "溶洞", "泸沽湖", "灯塔", "蓝冰", "雾凇", "古窑", "热带雨林", "星空露营", "绿皮火车", "渡轮"],
            "服装": ["运动", "瑜伽", "滑雪", "马术", "骑行", "民族", "冲锋"],
            "风格": ["森系", "国家地理", "日系清新", "胶片颗粒", "文艺胶片"],
            "姿势": ["瑜伽", "体操", "登顶", "踏石", "徒步", "展臂"],
            "状态": ["吹蒲公英", "放风筝", "接落叶", "踩水洼", "蹚水", "拾贝", "摘果", "浇花", "剪花", "扑蝶"],
        },
        "海滨度假": {
            "场景": ["沙滩", "礁石", "栈桥", "海岛", "马尔代夫", "巴厘岛", "夏威夷", "济州", "鼓浪屿", "渔村", "码头", "晒网", "灯塔", "摩天轮", "水上屋", "一号公路", "大洋路", "温泉", "洱海"],
            "服装": ["泳装", "泳衣", "比基尼", "纱笼", "沙滩", "防晒", "度假", "奥黛"],
            "风格": ["高饱和浓烈", "日系清新", "胶片颗粒", "国家地理"],
            "姿势": ["踏浪", "沙地", "拾贝", "奔跑", "水下", "秋千"],
            "状态": ["拾贝", "捧沙", "踏浪", "踩水洼", "蹚水", "喷壶", "晾衣"],
        },
        "夜色霓虹": {
            "场景": ["夜色商业街", "庙会", "夜市", "大排档", "火锅店", "洪崖洞", "涩谷", "道顿堀", "明洞", "时代广场", "灯笼老街", "渔火"],
            "服装": ["亮片", "晚礼服", "皮衣", "旗袍", "深V", "透视", "舞台"],
            "风格": ["赛博朋克", "蒸汽波", "港风", "电影感", "暗黑哥特", "复古海报"],
            "拍摄镜头": ["霓虹", "夜景", "追光", "烛光", "篝火", "光斑", "星芒", "雨丝", "拉丝"],
        },
        "日式和风": {
            "场景": ["涩谷", "京都", "竹林", "鸟居", "上野", "道顿堀", "北海道"],
            "服装": ["和服", "振袖", "浴衣"],
            "风格": ["日系清新", "日系胶片", "新海诚", "吉卜力", "和风物哀", "赛璐璐"],
            "姿势": ["正坐", "跪坐"],
            "状态": ["浴衣", "木屐"],
        },
        "欧美风情": {
            "场景": ["巴黎", "铁塔", "蒙马特", "薰衣草", "圣托里尼", "威尼斯", "佛罗伦萨", "托斯卡纳", "木屋", "草甸", "黑沙滩", "瀑布", "峡湾", "极光", "时代广场", "中央公园", "公路", "夏威夷", "迪拜", "大巴扎", "蓝城", "撒哈拉", "布拉格", "郁金香", "风车村", "伦敦", "圣彼得堡", "新西兰", "雨林", "草原日落", "星空露营"],
            "服装": ["欧式", "小黑裙", "爱德华", "宫廷", "五零", "茶裙", "婚纱", "礼服", "奥黛", "纱丽"],
            "风格": ["印象派", "古典油画", "水彩", "淡彩插画", "沙龙古典", "荷兰黄金时代", "复古海报", "复古日历女郎", "黑白纪实", "电影感", "奇幻史诗"],
        },
        "舞台演出": {
            "场景": ["舞台", "戏园", "戏台", "观众席"],
            "服装": ["戏曲", "水袖", "花旦", "青衣", "舞台", "宫装", "凤冠"],
            "风格": ["舞台追光", "明暗对照"],
            "拍摄镜头": ["追光", "舞台全景"],
        },
    }

    @classmethod
    def _build_theme_pools(cls):
        """按关键词把各栏目词条划入主题池；没匹配到任何主题的词条视为通用。"""
        cached = getattr(cls, "_THEME_POOLS", None)
        if cached is not None:
            return cached
        pools = {t: {} for t in cls.THEME_RULES}
        neutral = {}
        for cat in CATEGORY_ORDER:
            labels = [it["label"] for it in PRESETS[cat]]
            matched = set()
            for theme, rules in cls.THEME_RULES.items():
                kws = rules.get(cat, [])
                hit = [l for l in labels if any(k in l for k in kws)]
                pools[theme][cat] = hit
                matched.update(hit)
            neutral[cat] = [l for l in labels if l not in matched]
        cls._THEME_POOLS = (pools, neutral)
        return cls._THEME_POOLS

    # 组内内容去重：这些元素在一条提示词里只允许出现一次
    TAG_KEYWORDS = ("发丝", "长发", "裙摆", "裙裾", "披帛", "团扇", "折扇", "步摇", "珍珠",
                    "雨珠", "雨滴", "伞", "灯笼", "茶", "琴", "唇", "睫毛", "手镯", "耳环", "项链", "玉佩", "禁步")

    @classmethod
    def _tags_of(cls, cat, label):
        text = LOOKUP.get(cat, {}).get(label, "")
        return {t for t in cls.TAG_KEYWORDS if t in text}

    # 同类型唯一：姿势类 / 服装类（含各栏目中本质是姿势或描写服装的词条）
    POSE_TYPE_KEYWORDS = ("站", "坐", "跪", "蹲", "躺", "卧", "趴", "伸展", "伸懒腰", "抱膝", "蜷", "盘膝",
                          "倚", "凭栏", "支颐", "托腮", "打盹", "荡秋千", "踮脚", "跃", "撑地")
    CLOTH_TYPE_KEYWORDS = ("裙", "袖", "领口", "衣领", "衣褶", "扣", "鞋", "袜", "披帛", "缎", "蕾丝", "绣",
                           "针脚", "腰", "珠钗", "步摇", "手镯", "耳环", "耳坠", "项链", "胸针", "别针",
                           "璎珞", "禁步", "玉佩", "口红", "描眉", "梳发", "围裙", "晾衣", "叠衣", "织毛")

    @classmethod
    def _type_sets(cls):
        cached = getattr(cls, "_TYPE_SETS", None)
        if cached is not None:
            return cached
        sets = {c: {"pose": set(), "cloth": set()} for c in CATEGORY_ORDER}
        for cat in ("姿势", "状态", "镜头特写", "服装"):
            for it in PRESETS[cat]:
                label = it["label"]
                blob = label + it["text"][:40]
                if cat == "姿势":
                    sets[cat]["pose"].add(label)
                elif cat == "服装":
                    sets[cat]["cloth"].add(label)
                else:
                    if any(k in blob for k in cls.POSE_TYPE_KEYWORDS):
                        sets[cat]["pose"].add(label)
                    if any(k in blob for k in cls.CLOTH_TYPE_KEYWORDS):
                        sets[cat]["cloth"].add(label)
        cls._TYPE_SETS = sets
        return sets

    @classmethod
    def _draw_entry(cls, cat, themed_set, used_tags, banned=None):
        """从该栏目牌堆里抽一条：词条抽过即出堆，整副牌抽完才重洗（保证一轮内不重复）。
        优先满足：① 属于当前主题池 ② 组内元素不重复 ③ 不命中本组已出现的类型。
        逐级放宽：主题+去重 → 仅去重 → 直接取牌堆顶。"""
        banned = banned or set()
        alllabels = [it["label"] for it in PRESETS[cat]]
        deck = cls._DECKS.get(cat)
        if not deck:
            deck = alllabels[:]
            random.shuffle(deck)
            cls._DECKS[cat] = deck
        for relax in range(3):
            for label in list(deck):
                if label in banned:
                    continue
                if relax == 0 and themed_set and label not in themed_set:
                    continue
                if relax <= 1 and used_tags and (cls._tags_of(cat, label) & used_tags):
                    continue
                deck.remove(label)
                return label
            if not deck:
                deck = alllabels[:]
                random.shuffle(deck)
                cls._DECKS[cat] = deck
        return NONE_LABEL

    @classmethod
    def _random_combo(cls, solo=True):
        pools, neutral = cls._build_theme_pools()
        alllabels = {cat: [it["label"] for it in PRESETS[cat]] for cat in CATEGORY_ORDER}
        # 只保留场景/服装/风格都有词条的主题，保证主题完整可用
        themes_ok = [t for t, cm in pools.items() if all(len(cm.get(c, [])) > 0 for c in ("场景", "服装", "风格"))]
        theme = random.choice(themes_ok) if themes_ok else None
        tsets = cls._type_sets()

        def themed_set(cat):
            if theme and pools[theme].get(cat):
                return set(pools[theme][cat])
            base = neutral.get(cat) or alllabels[cat]
            # 主题没有姿势/状态池时，从通用池里剔除两类词条：
            # ① 绑定特定地点的（草地/沙滩/雪…） ② 古风专属的（古典舞/水袖/抚琴…不配欧美、夜色等主题）
            if cat in ("姿势", "状态"):
                bad = list(cls.SCENE_LOCKED_KEYWORDS)
                if theme != "古风国韵":
                    bad += cls.GUFU_POSE_KEYWORDS
                base = [l for l in base if not any(k in l for k in bad)] or base
            return set(base)

        used_tags = set()
        banned = set()   # 本组已出现的类型（姿势类/服装类），其他栏目不得再出同类型
        if solo:
            # 单人模式：随机不抽“双人·”姿势
            banned |= {it["label"] for it in PRESETS["姿势"] if it["label"].startswith("双人")}
        pick = {c: NONE_LABEL for c in CATEGORY_ORDER}

        # 随机“减负”：条目越多越容易被模型画成分镜/多视图。
        # 每组合固定抽核心四类（姿势/场景/服装/风格），其余四类只保留两类。
        extras = ["拍摄镜头", "镜头特写", "状态", "肤色"]
        random.shuffle(extras)
        keep = {"姿势", "场景", "服装", "风格"} | set(extras[:2])

        # 抽取顺序：姿势 → 场景 → 服装 → 镜头特写 → 拍摄镜头 → 肤色 → 风格 → 状态
        if "姿势" in keep:
            pick["姿势"] = cls._draw_entry("姿势", themed_set("姿势"), used_tags, banned)
            used_tags |= cls._tags_of("姿势", pick["姿势"])
            banned |= tsets["状态"]["pose"]   # 姿势已出现 → 状态中姿势类词条排除

        if "场景" in keep:
            pick["场景"] = cls._draw_entry("场景", themed_set("场景"), used_tags, banned)
            used_tags |= cls._tags_of("场景", pick["场景"])

        if "服装" in keep:
            pick["服装"] = cls._draw_entry("服装", themed_set("服装"), used_tags, banned)
            used_tags |= cls._tags_of("服装", pick["服装"])
            # 同类型唯一：服装已出现 → 特写/状态中服装类词条排除
            banned |= tsets["状态"]["cloth"] | tsets["镜头特写"]["cloth"]

        if "镜头特写" in keep:
            pick["镜头特写"] = cls._draw_entry("镜头特写", themed_set("镜头特写"), used_tags, banned)
            used_tags |= cls._tags_of("镜头特写", pick["镜头特写"])

        if "拍摄镜头" in keep:
            tset_shot = themed_set("拍摄镜头")
            # 已抽到特写时，拍摄镜头排除大远景/全景类，避免自相矛盾
            if pick["镜头特写"] != NONE_LABEL:
                tset_shot = {l for l in tset_shot if not any(k in l for k in cls.WIDE_SHOT_KEYWORDS)} or tset_shot
            pick["拍摄镜头"] = cls._draw_entry("拍摄镜头", tset_shot, used_tags, banned)
            used_tags |= cls._tags_of("拍摄镜头", pick["拍摄镜头"])

        if "肤色" in keep:
            pick["肤色"] = cls._draw_entry("肤色", themed_set("肤色"), used_tags, banned)
            used_tags |= cls._tags_of("肤色", pick["肤色"])

        if "风格" in keep:
            pick["风格"] = cls._draw_entry("风格", themed_set("风格"), used_tags, banned)
            used_tags |= cls._tags_of("风格", pick["风格"])

        if "状态" in keep:
            pick["状态"] = cls._draw_entry("状态", themed_set("状态"), used_tags, banned)
        return pick, (theme or "通用")

    # ------------------------------------------------------------------
    # 组合
    @staticmethod
    def _clean(text):
        return str(text).strip().rstrip("。．.，,；;、 ")

    @classmethod
    def _compose_joined(cls, lora, selections, solo=True):
        parts = []
        lora = (lora or "").strip()
        if lora:
            parts.append(cls._clean(lora))
        for cat in CATEGORY_ORDER:
            label = selections.get(cat, NONE_LABEL)
            if label == NONE_LABEL:
                continue
            text = LOOKUP[cat].get(label)
            if text:
                parts.append(cls._clean(text))
        if not parts:
            return ""
        # 融合拼接：用逗号把各条融成一段连续描述（而不是句号分隔的独立句子），
        # 避免“分镜清单”式的结构让模型输出多视图。
        tail = (
            "她是画面中唯一清晰可辨的人物，背景中的人群全部虚化成模糊的色块。"
            if solo
            else "画面中清晰可辨的人物有两位，背景中的人群全部虚化成模糊的色块。"
        )
        return (
            "这是一张单幅构图的画面，所有元素属于同一时刻的同一场景："
            + "，".join(parts)
            + "。画面为单一视点的单幅构图，"
            + tail
        )

    @classmethod
    def _compose_paragraph(cls, lora, selections, solo=True):
        sents = []

        # 开篇句：主体 + 风格
        opening = "这是一张以人物为主体的单幅画面，画面中央的年轻女子是绝对的视觉焦点，所有元素同属同一时刻的同一场景"
        style_label = selections.get("风格", NONE_LABEL)
        style_text = LOOKUP["风格"].get(style_label)
        if style_text:
            opening += "，" + cls._clean(style_text)
        sents.append(opening + "。")

        # 场景 → 服装 → 肤色 → 姿势 → 状态 → 特写 → 镜头
        scene = selections.get("场景", NONE_LABEL)
        if scene != NONE_LABEL and LOOKUP["场景"].get(scene):
            sents.append("她身处" + cls._clean(LOOKUP["场景"][scene]) + "。")

        cloth = selections.get("服装", NONE_LABEL)
        if cloth != NONE_LABEL and LOOKUP["服装"].get(cloth):
            sents.append("她穿着" + cls._clean(LOOKUP["服装"][cloth]) + "。")

        skin = selections.get("肤色", NONE_LABEL)
        if skin != NONE_LABEL and LOOKUP["肤色"].get(skin):
            sents.append("她的肤色" + cls._clean(LOOKUP["肤色"][skin]) + "。")

        pose = selections.get("姿势", NONE_LABEL)
        if pose != NONE_LABEL and LOOKUP["姿势"].get(pose):
            sents.append("此刻她" + cls._clean(LOOKUP["姿势"][pose]) + "。")

        state = selections.get("状态", NONE_LABEL)
        if state != NONE_LABEL and LOOKUP["状态"].get(state):
            sents.append(cls._clean(LOOKUP["状态"][state]) + "。")

        closeup = selections.get("镜头特写", NONE_LABEL)
        if closeup != NONE_LABEL and LOOKUP["镜头特写"].get(closeup):
            sents.append("画面的清晰焦点落在" + cls._clean(LOOKUP["镜头特写"][closeup]) + "。")

        shot = selections.get("拍摄镜头", NONE_LABEL)
        if shot != NONE_LABEL and LOOKUP["拍摄镜头"].get(shot):
            sents.append("镜头" + cls._clean(LOOKUP["拍摄镜头"][shot]) + "。")

        # 光照句：按画面里是否出现夜间元素自适应
        merged = "".join(sents)
        if any(k in merged for k in ["夜", "霓虹", "烛", "月光", "灯", "星空", "烟火", "烟花"]):
            sents.append(
                "光线来自场景中的人造光源，彩色光晕在空气里缓缓晕开，"
                "在她的衣料边缘勾出细碎的高光，浓重的阴影沉落在身后的暗处，明暗对比富有戏剧性。"
            )
        else:
            sents.append(
                "光线从画面左侧柔和地斜射而入，在人物的衣料边缘镀出一圈温暖的轮廓光，"
                "柔和的阴影落在身侧，整体明暗过渡细腻自然。"
            )

        # 收尾句
        who = (
            "画面中清晰可辨的人物只有她自己，背景中的人群全部虚化成模糊的色块。"
            if solo
            else "画面中清晰可辨的人物有两位，背景中的人群全部虚化成模糊的色块。"
        )
        sents.append(
            "整体构图均衡耐看，色彩层次分明，风格统一而情绪饱满，"
            "画面凝住了一个值得反复端详的瞬间；"
            "整张图为单一视点的单幅构图，所有元素同属这一刻的同一场景，" + who
        )

        prompt = "".join(sents)
        lora = (lora or "").strip()
        if lora:
            prompt = cls._clean(lora) + "。" + prompt
        return prompt

    # ------------------------------------------------------------------
    def run(self, **kwargs):
        lora = str(kwargs.get("lora触发词", "") or "")
        selections = {cat: str(kwargs.get(cat, NONE_LABEL) or NONE_LABEL) for cat in CATEGORY_ORDER}
        mode = str(kwargs.get("组合模式", "拼接模式") or "拼接模式")
        random_mode = str(kwargs.get("随机提示词", "无") or "无")
        solo = str(kwargs.get("人物人数", "单人") or "单人") != "双人"

        note = ""
        if random_mode == "重置随机记录":
            type(self)._DECKS.clear()
            note = "（随机牌堆已重置，重新洗牌）"
        elif random_mode == "全部随机（不重复）":
            selections, theme = self._random_combo(solo=solo)
            note = f"（本次随机主题：{theme}）"

        if mode == "完整段落模式":
            prompt = self._compose_paragraph(lora, selections, solo=solo)
        else:
            prompt = self._compose_joined(lora, selections, solo=solo)

        lines = []
        if lora.strip():
            lines.append("lora触发词：" + lora.strip())
        for cat in CATEGORY_ORDER:
            label = selections[cat]
            prefix = cat + "·"
            if label != NONE_LABEL and label.startswith(prefix):
                label = label[len(prefix):]  # 去掉与栏目名重复的前缀
            lines.append(f"{cat}：{label}")
        if note:
            lines.append(note)
        selected = "\n".join(lines)

        return (prompt, selected)


NODE_CLASS_MAPPINGS = {"SxQwkuaibo": SxQwkuaibo}
NODE_DISPLAY_NAME_MAPPINGS = {"SxQwkuaibo": "SxQwen 快播 · 中文提示词预设"}
