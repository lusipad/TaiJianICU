from __future__ import annotations

from core.models.story_tree import (
    CharacterVisualAnchor,
    StoryBranchNode,
    StoryChoiceOption,
    StoryClueItem,
    StoryEndingInfo,
    StoryNodeMedia,
    StoryRelationshipState,
    StoryTree,
    StoryVisualBeat,
    VisualBible,
)


def _media(url: str) -> StoryNodeMedia:
    return StoryNodeMedia(
        image_url=url,
        image_provider="builtin:nano-banana",
        image_status="ready",
        source_mode="builtin_asset",
    )


def build_honglou_complete_tree(
    *,
    tree_id: str,
    source_filename: str = "",
    source_text: str = "",
    source_run_id: str = "",
) -> StoryTree:
    work_title = "红楼梦·八十回后"
    visual_bible = VisualBible(
        art_style="古典东方电影诗意插画，大观园深秋潇湘疏雨、怡红夜灯与雪野苍茫，工笔意韵融合写实电影光影，细腻胶片颗粒，无文字水印",
        palette="黛青竹影、秋水残荷灰、宫灯琥珀金、绛红猩猩毡与雪原素白",
        lighting="秋雨绿窗微光、廊下纱灯暖影与苍茫雪夜天光，清冷典雅",
        camera_language="16:9 宽银幕古典影游镜头，以回廊、竹帘、月洞门构筑层次纵深",
        negative_prompt="文字, 字幕, 水印, 现代服饰, 廉价网游光效, 塑料质感, 多余手指",
        character_anchors=[
            CharacterVisualAnchor(
                name="贾宝玉",
                appearance="面若中秋之月、色如春晓之花的世家公子，眉宇间带着几分痴顽与深秋郁色，颈悬通灵宝玉",
                costume="绛红暗纹箭袖夹袍外罩石青貂褂，束发金玉小冠",
                color_accent="绛红与暖玉白",
                portrait_prompt="贾宝玉，古典世家少年公子，绛红暗纹夹袍配通灵宝玉，眉眼含愁立于秋灯竹影下，电影半身剧照",
                portrait_url="/static/theater/portrait-baoyu.jpg",
            ),
            CharacterVisualAnchor(
                name="林黛玉",
                appearance="两弯似蹙非蹙罥烟眉，一双似喜非喜含情目，神色清绝柔弱却自带风骨",
                costume="月白淡青缠枝暗纹素雅袄裙，披烟青轻纱披风",
                color_accent="月白与竹烟青",
                portrait_prompt="林黛玉，古典闺秀，罥烟眉含情目，月白淡青素雅袄裙立于潇湘馆秋雨竹窗前，电影半身剧照",
                portrait_url="/static/theater/portrait-daiyu.jpg",
            ),
            CharacterVisualAnchor(
                name="薛宝钗",
                appearance="唇不点而红、眉不画而翠的端庄闺秀，容止从容沉静，眼底藏着世故分寸",
                costume="淡藕荷素缎褙子配素净珍珠耳坠，领口微露金锁，手执团扇",
                color_accent="藕荷白与暗香金",
                portrait_prompt="薛宝钗，端庄古典世家闺秀，淡藕荷素缎褙子微露金锁，执团扇立于夜灯回廊下，电影半身剧照",
                portrait_url="/static/theater/portrait-baochai.jpg",
            ),
        ],
    )

    # ── Shared Clues / Tokens (8 items across Chapters 80–85) ────────────────
    clue_autumn_poem = StoryClueItem(
        clue_id="hl_clue_autumn_poem",
        name="《秋窗风雨夕》残稿",
        category="物证",
        summary="黛玉于潇湘馆孤灯下所作残稿，墨迹犹湿，句句皆带离愁绝响，字缝间暗藏她对园中风声日紧的警觉。",
        acquired_at_node="node_hl_81_xiaoxiang",
        is_key=True,
    )
    clue_handkerchief = StoryClueItem(
        clue_id="hl_clue_handkerchief",
        name="旧题诗二尺绢帕",
        category="物证",
        summary="当年宝玉遣晴雯送与黛玉的旧帕，上面三首绝句字迹未褪，是「木石前盟」最深的信物。",
        acquired_at_node="node_hl_81_xiaoxiang",
        is_key=True,
    )
    clue_hairpin = StoryClueItem(
        clue_id="hl_clue_hairpin",
        name="迎春遗落累丝金凤钗",
        category="物证",
        summary="紫菱洲缀锦楼廊下拾得，钗身微弯，夹带着司棋旧托的半张字条，指明孙绍祖手中那张五千两旧契多有涂改。",
        acquired_at_node="node_hl_81_ziling",
        is_key=True,
    )
    clue_pawn_ledger = StoryClueItem(
        clue_id="hl_clue_pawn_ledger",
        name="荣府典当与官银亏空暗册",
        category="隐秘",
        summary="平儿含泪收检的密账副本：荣国府这两年早已入不敷出，连宫中省亲旧债与外头放印子钱的暗线都快捂不住。",
        acquired_at_node="node_hl_81_fengjie",
        is_key=True,
    )
    clue_dim_jade = StoryClueItem(
        clue_id="hl_clue_dim_jade",
        name="骤失光华的通灵宝玉",
        category="隐秘",
        summary="深秋枯棠夜发之后，通灵宝玉忽然冰冷晦暗，背面「莫失莫忘」四字隐隐生雾，似在预示大劫将至。",
        acquired_at_node="node_hl_82_begonia",
        is_key=False,
    )
    clue_debt_contract = StoryClueItem(
        clue_id="hl_clue_debt_contract",
        name="孙府五千两旧借据抄本",
        category="物证",
        summary="探春在秋爽斋连夜对出的真契抄本，证实贾赦当年所抵实为虚账，孙绍祖借机挟制迎春、勾结外官施压荣府。",
        acquired_at_node="node_hl_82_sun_debt",
        is_key=True,
    )
    clue_swap_plot = StoryClueItem(
        clue_id="hl_clue_swap_plot",
        name="凤姐「掉包成亲」密计风声",
        category="人物",
        summary="紫鹃隔着暖阁竹帘听来的半句秘议：贾母病重，凤姐献计以「金玉良缘」偷梁换柱，瞒着宝玉择日迎娶宝钗。",
        acquired_at_node="node_hl_83_swap_plot",
        is_key=True,
    )
    clue_taixu_scroll = StoryClueItem(
        clue_id="hl_clue_taixu_scroll",
        name="太虚幻境十二钗判词真解",
        category="暗号",
        summary="梦入太虚雪梅仙阙所得醒世残句：「好一似食尽鸟投林，落了片白茫茫大地真干净」——看破繁华虚幻的终极钥匙。",
        acquired_at_node="node_hl_83_imperial_edict",
        is_key=True,
    )

    # ── Root (第八十回末 · 原著公版断点) ──────────────────────────────────────
    root_text = (
        source_text.strip()
        if source_text.strip()
        else (
            "第八十回末 紫菱洲秋风乍起\n\n"
            "那时迎春已来家好半日，孙家的婆娘媳妇等人已待过晚饭，打发回家去了。"
            "迎春方哭哭啼啼的在王夫人房中诉委曲，说孙绍祖一味好色，好赌酗酒，家中所有的媳妇丫头将及淫遍，稍微劝他一两句，便骂她是「醋老婆」，又指着鼻子骂道：「你别和我充夫人娘子！你老子使了我五千银子，把你准折卖给我的！」\n\n"
            "王夫人并众姊妹无不落泪。王夫人只得用言语解劝说：「已是遇见了这不晓事的人，可怎么样呢。我的儿，这也是你的命。」迎春一连住了三日，才往邢夫人那边去；又住了两日，孙家便遣人凶神似的来接。迎春虽不愿去，无奈惧孙绍祖之恶，只得勉强忍情作辞，含泪登车而去。\n\n"
            "这日中秋已过，天气骤凉。宝玉自晴雯去后，本就终日恍恍惚惚，如今见二姐姐活生生跌入火坑，心里更似压了一块湿透的寒石。他独自出了怡红院，顺着青石甬道往紫菱洲来。\n\n"
            "才走到蓼溆一带，便觉光景大异往日：昔年这里花红叶绿、水波潋滟，如今却只剩一片枯荷败苇，满目萧疏。缀锦楼朱门紧锁，门环上落着两片枯黄的梧桐叶，秋风一吹，扑簌簌滚下台阶。\n\n"
            "正立在石桥边发怔，忽见三个去处各起微澜——\n"
            "竹林深处，潇湘馆的绿纱窗里早早挑起一盏孤灯，隐约传来林黛玉压抑的低咳与翻动诗笺的沙沙声；\n"
            "脚下紫菱洲廊檐阴影里，一点暗金微光闪过，似是迎春临行仓促遗落之物；\n"
            "而东边角门外，平儿正提着一盏素色灯笼，步履匆匆往王熙凤院里去，袖口隐约露出几张盖着当铺朱印的折纸。\n\n"
            "大观园的秋风越发紧了。这一步踏向何处，荣宁二府与众姊妹的命运，便从今夜分岔。"
        )
    )

    node_root = StoryBranchNode(
        node_id="root",
        parent_id=None,
        chapter_number=80,
        title="第八十回末 · 紫菱洲秋风起",
        chapter_subtitle="迎春哭辞归孙府 · 晴雯既夭园中冷 · 大观园命运由此分岔",
        branch_label="原著前八十回真断点",
        status="root",
        text=root_text,
        summary="承接《红楼梦》第八十回末原著断点：迎春泣别荣府，晴雯已夭，秋深园冷，宝玉独行紫菱洲面临三条关键去向。",
        media=_media("/static/theater/scene-honglou-ziling.jpg"),
        ambience_preset="river_fog",
        relationships=[
            StoryRelationshipState(character_name="林黛玉", trust=2, tension=4, mood="孤灯听雨，忧思难遣"),
            StoryRelationshipState(character_name="薛宝钗", trust=0, tension=2, mood="端庄自持，暗察府势"),
            StoryRelationshipState(character_name="贾探春", trust=1, tension=3, mood="忧心家计，锐意谋断"),
            StoryRelationshipState(character_name="王熙凤", trust=0, tension=4, mood="强撑病体，捉襟见肘"),
        ],
        clues=[],
        beats=[
            StoryVisualBeat(
                beat_id="hl_root_b1",
                label="第一幕 · 迎春哭辞，紫菱洲空锁",
                start_paragraph=0,
                camera_note="迎春被孙家接走，宝玉独赴紫菱洲，满目枯荷败苇。",
                focus_characters=["贾宝玉"],
                media=_media("/static/theater/scene-honglou-ziling.jpg"),
            ),
            StoryVisualBeat(
                beat_id="hl_root_b2",
                label="第二幕 · 潇湘孤灯，三路风声起",
                start_paragraph=5,
                camera_note="竹林孤灯、廊下金光、角门当票，秋夜三处暗流同时浮现。",
                focus_characters=["贾宝玉", "林黛玉"],
                media=_media("/static/theater/scene-honglou-xiaoxiang.jpg"),
            ),
        ],
        choices=[
            StoryChoiceOption(
                id="hl_ch81_xiaoxiang",
                title="踏雨访潇湘：与黛玉共读残词",
                tone_tag="木石前盟 · 诗意情深",
                emotional_direction="舍下世俗纷扰，直赴潇湘馆探望病中黛玉，守护二人心迹。",
                character_focus=["贾宝玉", "林黛玉"],
                hook_excerpt="绿窗竹影间一灯如豆，黛玉正欲将新写就的《秋窗风雨夕》残稿付之一炬……",
                consequences=["林黛玉信任大幅提升", "获得关键信物《旧题诗绢帕》", "开启木石前盟与掉包暗局线"],
                preview_image_url="/static/theater/scene-honglou-xiaoxiang.jpg",
                child_node_ids=["node_hl_81_xiaoxiang"],
            ),
            StoryChoiceOption(
                id="hl_ch81_ziling",
                title="驻足紫菱洲：拾钗追查孙家旧账",
                tone_tag="姊妹情义 · 抽丝剥茧",
                emotional_direction="弯腰拾起廊下金光，追查孙绍祖五千两旧债背后的真相。",
                character_focus=["贾宝玉", "薛宝钗"],
                hook_excerpt="那是一支微弯的累丝金凤钗，钗脚缠着半纸密字，恰逢宝钗与探春行至桥头……",
                consequences=["获得物证《迎春累丝金凤钗》", "开启探春理账与救迎春线", "薛宝钗与贾探春好感上升"],
                preview_image_url="/static/theater/scene-honglou-ziling.jpg",
                child_node_ids=["node_hl_81_ziling"],
            ),
            StoryChoiceOption(
                id="hl_ch81_fengjie",
                title="绕道凤姐院：窥破荣府亏空暗册",
                tone_tag="家族暗流 · 兴衰先兆",
                emotional_direction="悄步尾随平儿至凤姐院外，直面荣国府繁华表象下的惊天亏空。",
                character_focus=["贾宝玉", "薛宝钗"],
                hook_excerpt="屋里算盘声戛然而止，凤姐一声冷笑：「外头看着还是烈火烹油，里头早只剩空架子了！」",
                consequences=["获得隐秘《荣府典当与官银亏空暗册》", "提前察觉抄家危机", "可解锁探春擎天与太虚醒悟线"],
                preview_image_url="/static/theater/scene-honglou-yihong.jpg",
                child_node_ids=["node_hl_81_fengjie"],
            ),
        ],
    )

    # ── Chapter 81: Three Divergent Branches ──────────────────────────────────
    node_81_xiaoxiang = StoryBranchNode(
        node_id="node_hl_81_xiaoxiang",
        parent_id="root",
        choice_id="hl_ch81_xiaoxiang",
        choice_title="踏雨访潇湘：与黛玉共读残词",
        chapter_number=81,
        title="第八十一回 · 潇湘夜雨读残稿",
        chapter_subtitle="竹影孤灯阻焚诗 · 旧帕未褪木石盟",
        branch_label="分支 A · 潇湘木石线",
        status="completed",
        text=(
            "第八十一回 潇湘馆秋雨阻焚稿 紫鹃窗前话凉薄\n\n"
            "宝玉不及回院取伞，只把外头石青披风往肩上一拢，便踩着湿润的鹅卵石，径往沁芳溪西岸的潇湘馆来。才转过翠竹夹道，细雨便顺着竹叶一滴滴滚落下来，打在石阶上，听着竟比往日更冷清几分。\n\n"
            "紫鹃正站在檐下收鸟笼，一见是他，忙低声拦道：「二爷怎么这时候冒雨跑来？姑娘才喝了半盏燕窝粥，听见二姑娘被孙家接走，方才又哭了一场，这会儿正闷在里间烤火呢。」\n\n"
            "宝玉轻轻掀起竹帘，见屋里只点了一支素蜡，火苗被窗缝钻进来的风吹得一明一暗。黛玉歪在临窗榻上，身上披着一件月白旧夹袄，手里却捏着几张刚墨干的诗笺，正缓缓凑向炭盆边。\n\n"
            "「妹妹使不得！」宝玉抢步上前，一把按住她手腕，只觉她指尖冰凉得像块浸了井水的玉，「好端端的词稿，怎么又要烧？」\n\n"
            "黛玉抬眼看他，眼圈微红，嘴角却抿起一丝极淡的冷笑：「留着做什么？前儿晴雯去了，今日二姐姐又活活进了狼窝。这园子里的花儿草儿，哪一株能长久？烧了干净，省得日后落进俗人眼里，反倒糟蹋了。」\n\n"
            "宝玉把那几页《秋窗风雨夕》残稿小心展平，压在青瓷镇纸下，又从袖袋里取出自己平日贴身收着的一方旧绢帕——正是前年遣晴雯送与她题诗的二尺白绫，如今边角虽已微黄，上面的墨迹却依旧清丽如昨。\n\n"
            "「妹妹看，」宝玉声音放得极轻，生怕惊散了这满室暖意，「世上的人纵然都变了心，老太太、太太纵然只顾着体面章程，我心里却只有一句话：紫菱洲空了，潇湘馆绝不能空。明日我便去求老太太，先替二姐姐讨个公道，再不叫你一个人夜夜对着竹子落泪。」\n\n"
            "黛玉望着那方旧帕，怔了半晌，泪珠终究滚落一滴，正洇在「眼空蓄泪泪空垂」那句诗旁。她轻轻叹道：「你呀，总说这些傻话。昨儿我还听雪雁悄悄说，南边薛姨妈那边最近走动得勤，太太屋里又常关起门来和凤姐姐商议。宝玉，我怕的不是秋雨冷，我怕的是这府里，连老太太也护不住咱们了。」\n\n"
            "窗外一阵急风扫过千竿翠竹，簌簌如潮。宝玉心头猛然一紧——就在这时，怡红院的小丫鬟坠儿急慌慌打着灯笼跑来叩门：「二爷快回去瞧瞧罢！院里那棵枯死了大半年的西府海棠，今儿夜里竟无缘无故开出半树花来，屋里人都吓呆了！」"
        ),
        summary="宝玉冒雨探访潇湘馆，拦下黛玉焚诗，得《秋窗风雨夕》残稿与旧帕信物；忽报怡红院枯棠夜发，不祥之兆骤起。",
        media=_media("/static/theater/scene-honglou-xiaoxiang.jpg"),
        ambience_preset="rain_night",
        consequence_notices=[
            "林黛玉 信任 +25（木石前盟愈深）",
            "获得关键物证：《秋窗风雨夕》残稿、旧题诗二尺绢帕",
        ],
        relationships=[
            StoryRelationshipState(character_name="林黛玉", trust=3, tension=2, mood="泪落旧帕，芳心暗系"),
            StoryRelationshipState(character_name="薛宝钗", trust=0, tension=3, mood="衡芜静观，礼数周全"),
            StoryRelationshipState(character_name="贾探春", trust=1, tension=3, mood="忧思家变，静待时机"),
            StoryRelationshipState(character_name="王熙凤", trust=0, tension=5, mood="暗筹婚计，顾此失彼"),
        ],
        clues=[clue_autumn_poem, clue_handkerchief],
        beats=[
            StoryVisualBeat(
                beat_id="hl_81a_b1",
                label="第一幕 · 绿窗孤灯，抢救残稿",
                start_paragraph=0,
                camera_note="宝玉踏雨入潇湘馆，于炭盆边拦下黛玉焚烧诗稿。",
                focus_characters=["贾宝玉", "林黛玉"],
                media=_media("/static/theater/scene-honglou-xiaoxiang.jpg"),
            ),
            StoryVisualBeat(
                beat_id="hl_81a_b2",
                label="第二幕 · 枯棠夜发急报",
                start_paragraph=7,
                camera_note="黛玉道出府中暗流，怡红院突传枯死海棠夜开奇兆。",
                focus_characters=["林黛玉", "贾宝玉"],
                media=_media("/static/theater/scene-honglou-yihong.jpg"),
            ),
        ],
        choices=[
            StoryChoiceOption(
                id="hl_to_82_begonia",
                title="即刻回怡红院：查验枯棠夜发异兆",
                tone_tag="悬疑先兆 · 玉失光华",
                emotional_direction="速回怡红院察看海棠反常开花之异，追查通灵玉变故。",
                character_focus=["贾宝玉", "薛宝钗"],
                hook_excerpt="月色下的海棠开得妖异惨白，袭人却失声惊呼：「二爷脖子上的玉，怎么乌沉沉的没了光？」",
                consequences=["获得线索《骤失光华的通灵宝玉》", "直面荣府衰败与太虚幻梦"],
                preview_image_url="/static/theater/scene-honglou-yihong.jpg",
                child_node_ids=["node_hl_82_begonia"],
            ),
            StoryChoiceOption(
                id="hl_to_82_poem_oath",
                title="留在潇湘馆：与黛玉、紫鹃暗定退路",
                tone_tag="破局情深 · 暗谋生路",
                emotional_direction="不理海棠吉凶，趁夜与黛玉、紫鹃细问王夫人与凤姐动向，早作筹谋。",
                character_focus=["贾宝玉", "林黛玉"],
                hook_excerpt="紫鹃咬牙低声道：「二爷若真护姑娘，今夜就该拿定主意——莫等花轿抬到二门口才醒！」",
                consequences=["林黛玉信任再升", "提前警觉凤姐「掉包」密谋"],
                preview_image_url="/static/theater/scene-honglou-xiaoxiang.jpg",
                child_node_ids=["node_hl_82_poem_oath"],
            ),
            StoryChoiceOption(
                id="hl_to_82_sun_debt_from_a",
                title="连夜访秋爽斋：邀探春合议救迎春",
                tone_tag="姊妹同心 · 谋断自救",
                emotional_direction="带黛玉嘱托前往秋爽斋，与探春、宝钗商议如何替迎春讨回公道。",
                character_focus=["贾宝玉", "薛宝钗"],
                hook_excerpt="秋爽斋里灯火通明，探春正把一叠旧借据拍在花梨大案上：「五千两银子？他孙绍祖好大的胆！」",
                consequences=["获得关键物证《孙府五千两旧借据抄本》", "开启理账护园分支"],
                preview_image_url="/static/theater/scene-honglou-ziling.jpg",
                child_node_ids=["node_hl_82_sun_debt"],
            ),
        ],
    )

    node_81_ziling = StoryBranchNode(
        node_id="node_hl_81_ziling",
        parent_id="root",
        choice_id="hl_ch81_ziling",
        choice_title="驻足紫菱洲：拾钗追查孙家旧账",
        chapter_number=81,
        title="第八十一回 · 紫菱洲拾钗遇宝钗",
        chapter_subtitle="金凤微弯藏密字 · 姊妹廊下议中山狼",
        branch_label="分支 B · 紫菱追账线",
        status="completed",
        text=(
            "第八十一回 紫菱洲残荷拾凤钗 缀锦楼冷雨论世情\n\n"
            "宝玉终究放心不下迎春，顺着石阶走上缀锦楼空廊，弯腰拨开几片湿透的枯梧桐叶，指尖果然触到一物冷硬。\n\n"
            "拎起灯笼细看，竟是一支累丝金凤钗——正是迎春平日最常戴的那一支，如今凤翅一侧竟被生生拗弯了半寸。更奇的是，钗股上紧紧缠着半张揉皱的麻纸，借着昏黄灯光辨认，上面歪歪扭扭写着两行小字：\n"
            "「司棋姐姐旧日托信：大老爷当年与孙家并非实欠五千两，乃是替大同府垫还官项，契上有涂改墨痕。若遭逼迫，可查荣府库房癸丑年旧档。」\n\n"
            "宝玉看得手微微发抖，正要把那半张纸收进怀里，忽听桥头传来一阵轻缓的脚步声，伴着莺儿清脆的嗓音：「姑娘当心石板滑，这紫菱洲没人住，青苔都长厚了。」\n\n"
            "宝玉回头，只见薛宝钗披着一件淡藕荷素缎斗篷，手里执着一柄素面团扇，身后跟着探春与侍书。三人见宝玉独自立在空楼前，皆是一怔。\n\n"
            "探春先开了口，眉峰微凛：「二哥哥怎么也到这里来了？方才二姐姐走得急，我怕她房里还遗了什么体己物件，特意和宝姐姐过来瞧瞧。」\n\n"
            "宝玉也不瞒着，径直将那支弯折的金凤钗与纸条递上前去。探春才扫了两眼，脸色顿时沉如秋水：「好个中山狼！我早道大老爷虽糊涂，何至于平白欠他五千两银子？原是他拿旧官项做文章，借着忠顺王府外头的势，来拿捏咱们府里的姑娘！」\n\n"
            "一旁的宝钗却神色沉静，缓缓接过纸条看了片刻，轻声劝道：「三妹妹且息怒，宝兄弟也莫要冲动。这纸条若是真的，牵扯的便不止是孙家一门亲事，更是大老爷从前经手大同官银的旧案。若是贸然捅破了，二姑娘未必救得回来，反倒叫外头盯着咱们家的人抓了把柄。」\n\n"
            "「宝姐姐说得是稳妥，」探春冷笑一声，目光灼灼望向宝玉，「可若一味忍气吞声，今日卖一个二姐姐，明日人家便要踩到荣国府大堂上来！二哥哥，这支钗子在你手里，你是听宝姐姐的按兵不动，还是随我回秋爽斋，连夜核对库房旧账？」"
        ),
        summary="宝玉于紫菱洲拾得迎春累丝金凤钗与司棋暗字，偶遇宝钗、探春，揭开孙绍祖借大同旧官项伪造五千两欠契的黑幕。",
        media=_media("/static/theater/scene-honglou-ziling.jpg"),
        ambience_preset="river_fog",
        consequence_notices=[
            "获得关键物证：迎春遗落累丝金凤钗",
            "贾探春 信任 +18，薛宝钗 信任 +12",
        ],
        relationships=[
            StoryRelationshipState(character_name="林黛玉", trust=1, tension=4, mood="空候潇湘，微觉落寞"),
            StoryRelationshipState(character_name="薛宝钗", trust=1, tension=2, mood="审时度势，暗劝稳妥"),
            StoryRelationshipState(character_name="贾探春", trust=2, tension=2, mood="锐意查账，引为同道"),
            StoryRelationshipState(character_name="王熙凤", trust=0, tension=5, mood="闻风戒备，生怕翻账"),
        ],
        clues=[clue_hairpin],
        choices=[
            StoryChoiceOption(
                id="hl_ziling_to_debt",
                title="随探春赴秋爽斋：连夜核对库房旧契",
                tone_tag="抽丝剥茧 · 护妹兴革",
                emotional_direction="与探春、宝钗彻夜查账，握实孙家伪契与外债铁证。",
                character_focus=["贾宝玉", "薛宝钗"],
                hook_excerpt="秋爽斋的烛火彻夜未熄，一册尘封的癸丑年总账正等待启封……",
                consequences=["获得铁证《孙府五千两旧借据抄本》", "开启探春擎天保园路线"],
                preview_image_url="/static/theater/scene-honglou-ziling.jpg",
                child_node_ids=["node_hl_82_sun_debt"],
            ),
            StoryChoiceOption(
                id="hl_ziling_to_begonia",
                title="先回怡红院定神：却逢枯棠夜发异象",
                tone_tag="悬疑异兆 · 宿命暗涌",
                emotional_direction="听宝钗劝暂不打草惊蛇，回怡红院时却撞见海棠反常夜开。",
                character_focus=["贾宝玉", "薛宝钗"],
                hook_excerpt="刚踏进怡红院月亮门，一阵冷香扑面——那棵死透的海棠竟满枝绽出惨白花蕊……",
                consequences=["获得线索《骤失光华的通灵宝玉》", "导向太虚幻境与掉包暗局"],
                preview_image_url="/static/theater/scene-honglou-yihong.jpg",
                child_node_ids=["node_hl_82_begonia"],
            ),
        ],
    )

    node_81_fengjie = StoryBranchNode(
        node_id="node_hl_81_fengjie",
        parent_id="root",
        choice_id="hl_ch81_fengjie",
        choice_title="绕道凤姐院：窥破荣府亏空暗册",
        chapter_number=81,
        title="第八十一回 · 凤姐院外窥暗账",
        chapter_subtitle="算盘冷响破繁华 · 典当朱印映危局",
        branch_label="分支 C · 荣府暗账线",
        status="completed",
        text=(
            "第八十一回 王熙凤病中理空账 俏平儿灯下拭寒泪\n\n"
            "宝玉见平儿神色不对，心头一动，便悄步绕过穿堂，沿着东边抄手游廊来到凤姐院外。此时天色已黑透，檐下两盏纱灯在冷风里摇来晃去，窗纸上投出凤姐清瘦了许多的侧影。\n\n"
            "屋里先是一阵急促的算盘珠子乱响，接着「啪」地一声，竟像是一本厚账册被人狠狠摔在炕桌上。\n\n"
            "「别拨拉了！」凤姐的声音沙哑里带着几分压不住的燥气，「上个月宫里太监又来打秋风，两千两银子说要就要；前儿老太太寿礼、昨儿二姑娘回门，哪一样不要现银子垫？外头看着咱们荣国府还是烈火烹油、鲜花着锦，里头早只剩下一具空架子了！」\n\n"
            "平儿低低啜泣了一声，劝道：「奶奶身子本来就虚，大夫再三嘱咐切忌动怒。实在周转不开，把咱们箱底那两对金累丝镯子再悄悄当出去，先应付过这个月月钱罢……」\n\n"
            "「当？」凤姐惨然一笑，「金陵当铺的朱票都叠了半尺高！更要命的是，外头放出去那几笔月息银子，如今被人递了风声到御史台。平儿，若再不寻个稳妥靠山——比如薛家那边的实底，或是早些断掉外头那些脏账，只怕不等明年开春，锦衣卫的封条就要贴到宁荣街口上了！」\n\n"
            "宝玉立在廊柱阴影里，只觉浑身发冷，素日里最厌听的「经济仕途」「银钱账目」，此刻竟化作一把悬在合家老小头顶的冰刃。恰在此时，平儿端着残茶推门出来，迎面撞见宝玉，吓得手一抖，怀里滑落一册折好的《荣府典当与官银亏空暗册》副本。\n\n"
            "平儿见是宝玉，反倒咬了咬牙，反手把那册暗账塞进宝玉袖中，低声道：「二爷既听见了，便别再只顾着在园子里写诗作画。三姑娘心明眼亮，林姑娘身子又弱，这本账……二爷好歹心里有个数，千万莫叫奶奶知道是我给的。」"
        ),
        summary="宝玉在凤姐院外撞破荣国府外强中干、内囊已尽的真相，平儿暗将《荣府典当与官银亏空暗册》托付于他。",
        media=_media("/static/theater/scene-honglou-yihong.jpg"),
        ambience_preset="teahouse_ember",
        consequence_notices=[
            "获得关键隐秘：荣府典当与官银亏空暗册",
            "王熙凤 紧张度上升，贾探春线暗通",
        ],
        relationships=[
            StoryRelationshipState(character_name="林黛玉", trust=2, tension=3, mood="不知危局，犹盼佳音"),
            StoryRelationshipState(character_name="薛宝钗", trust=1, tension=2, mood="洞悉世情，静待婚议"),
            StoryRelationshipState(character_name="贾探春", trust=2, tension=3, mood="急欲断尾，重整内务"),
            StoryRelationshipState(character_name="王熙凤", trust=0, tension=6, mood="焦头烂额，孤注一掷"),
        ],
        clues=[clue_pawn_ledger],
        choices=[
            StoryChoiceOption(
                id="hl_fengjie_to_debt",
                title="持暗册寻探春与宝钗：共商清账断尾之策",
                tone_tag="力挽狂澜 · 断尾自救",
                emotional_direction="将平儿托付的亏空暗册交与探春、宝钗，谋划如何在抄家前清债保族。",
                character_focus=["贾宝玉", "薛宝钗"],
                hook_excerpt="探春翻开当票账册，指尖发白：「原来连御史台都盯上了……还好今夜还不算太晚！」",
                consequences=["获得《孙府五千两旧借据抄本》", "大幅提升理账保园成功率"],
                preview_image_url="/static/theater/scene-honglou-ziling.jpg",
                child_node_ids=["node_hl_82_sun_debt"],
            ),
            StoryChoiceOption(
                id="hl_fengjie_to_begonia",
                title="怀揣暗册返怡红院：惊见枯棠夜开与玉失光",
                tone_tag="宿命警示 · 太虚将启",
                emotional_direction="满心沉重回到怡红院，正遇枯棠反季绽放、通灵玉骤失灵光。",
                character_focus=["贾宝玉", "林黛玉"],
                hook_excerpt="满院丫鬟争道祥瑞，唯独宝玉摸着胸前冰冷的玉石，想起凤姐那句「只剩空架子」……",
                consequences=["获得线索《骤失光华的通灵宝玉》", "直通太虚幻境与掉包惊变"],
                preview_image_url="/static/theater/scene-honglou-yihong.jpg",
                child_node_ids=["node_hl_82_begonia"],
            ),
        ],
    )

    # ── Chapter 82: Three Deepening Nodes ─────────────────────────────────────
    node_82_begonia = StoryBranchNode(
        node_id="node_hl_82_begonia",
        parent_id="node_hl_81_xiaoxiang",
        choice_id="hl_to_82_begonia",
        choice_title="即刻回怡红院：查验枯棠夜发异兆",
        chapter_number=82,
        title="第八十二回 · 枯棠夜发，通灵失光",
        chapter_subtitle="半树妖花映冷月 · 莫失莫忘起寒雾",
        branch_label="第 82 回 · 怡红惊兆",
        status="completed",
        text=(
            "第八十二回 枯海棠秋夜反花开 通灵玉无端失灵彩\n\n"
            "回到怡红院时，月亮恰从云缝里钻出来，冷冷照在院中那株西府海棠上。这棵海棠自前年晴雯病重起便渐渐枯萎，今年春夏连一片新叶也没抽，原打算开春砍了做柴，谁料今夜竟在半枯的枝桠上，忽地绽出一簇簇惨白带粉的花蕾，在秋风里簌簌颤动。\n\n"
            "袭人、麝月与几个小丫头围在树下，又惊又喜。袭人笑道：「定是老太太病要大安，或是二爷今年有什么大喜事，才感得枯木逢春呢！快去禀报太太和老太太，也好冲冲喜。」\n\n"
            "宝玉却一步也迈不动。他伸手轻触一瓣海棠，花瓣冰凉湿润，指尖一碰便整朵簌簌坠落，化作一地零星残红。他忽然想起晴雯临终那夜，院里也是这般冷月清辉。\n\n"
            "「什么大喜事……」宝玉喃喃低语，「该开不开，不该开偏开，分明是妖兆！」\n\n"
            "话音未落，他忽觉胸口一沉，忙低头去摸那块自落草便衔在口中的通灵宝玉——平日温润剔透、自带微光的宝玉，此刻竟晦暗如一块普通青石，凉得刺骨，背面「莫失莫忘，仙寿恒昌」八个字仿佛蒙了一层散不去的寒雾。\n\n"
            "袭人见状失色，正要伸手来接，门外忽然传来周瑞家的急促脚步声：「二爷可在屋里？宫里方才递了口信来，说贤德妃娘娘身子欠安，老爷已连夜入宫候旨；老太太听见风声急火攻心，这会儿正叫太太和凤奶奶在暖阁里商议冲喜的大事呢！」\n\n"
            "「冲喜」二字如一道冷雷劈在耳畔。宝玉猛地抬头——暖阁里商议的是谁的亲事？而宫中元妃的病讯，又意味着什么？"
        ),
        summary="怡红院枯死海棠深秋反季开花，通灵宝玉骤失光华；同夜传出元妃病笃、贾母急病欲办冲喜婚事的双重风暴。",
        media=_media("/static/theater/scene-honglou-yihong.jpg"),
        ambience_preset="rain_night",
        consequence_notices=[
            "获得隐秘线索：骤失光华的通灵宝玉",
            "风暴迫近：元妃病讯与暖阁「冲喜」秘议同时降临",
        ],
        relationships=[
            StoryRelationshipState(character_name="林黛玉", trust=3, tension=4, mood="闻枯棠花开，心惊不祥"),
            StoryRelationshipState(character_name="薛宝钗", trust=1, tension=3, mood="默然守礼，难违母命"),
            StoryRelationshipState(character_name="贾探春", trust=2, tension=4, mood="忧心元妃，暗察外朝"),
            StoryRelationshipState(character_name="王熙凤", trust=-1, tension=7, mood="急献掉包计，力保冲喜"),
        ],
        clues=[clue_autumn_poem, clue_handkerchief, clue_dim_jade],
        choices=[
            StoryChoiceOption(
                id="hl_82b_to_swap",
                title="潜赴贾母暖阁外：探听「冲喜」秘计",
                tone_tag="悬念逼近 · 掉包风声",
                emotional_direction="抢在众人定局之前，暗中探明凤姐与王夫人商议的婚事真相。",
                character_focus=["贾宝玉", "林黛玉"],
                hook_excerpt="暖阁竹帘后，凤姐压低嗓音道：「老太太，只有个掉包儿的法子，既顺了宝兄弟的痴性，又能娶进宝姑娘……」",
                consequences=["获得关键人证《凤姐掉包密计风声》", "可提前营救黛玉，解锁南归或真结局"],
                preview_image_url="/static/theater/scene-honglou-yihong.jpg",
                child_node_ids=["node_hl_83_swap_plot"],
            ),
            StoryChoiceOption(
                id="hl_82b_to_taixu",
                title="握玉入梦：重游太虚幻境求破劫真解",
                tone_tag="宿命奇境 · 警幻点化",
                emotional_direction="紧握晦暗的通灵宝玉伏案而眠，循冥冥指引重入太虚雪梅仙阙。",
                character_focus=["贾宝玉", "林黛玉"],
                hook_excerpt="白玉牌坊在云雪中重现，警幻仙姑叹道：「痴儿，金陵十二钗正册，今日且容你再看一回！」",
                consequences=["获得隐藏真结局钥匙《太虚判词真解》", "洞彻荣宁二府兴衰定数"],
                preview_image_url="/static/theater/scene-honglou-taixu.jpg",
                child_node_ids=["node_hl_83_imperial_edict"],
            ),
        ],
    )

    node_82_poem_oath = StoryBranchNode(
        node_id="node_hl_82_poem_oath",
        parent_id="node_hl_81_xiaoxiang",
        choice_id="hl_to_82_poem_oath",
        choice_title="留在潇湘馆：与黛玉、紫鹃暗定退路",
        chapter_number=82,
        title="第八十二回 · 潇湘夜誓，折竹为盟",
        chapter_subtitle="紫鹃泣谏破流言 · 双心早定江南约",
        branch_label="第 82 回 · 潇湘定盟",
        status="completed",
        text=(
            "第八十二回 紫鹃泣谏破虚言 潇湘夜雨定南约\n\n"
            "「什么海棠开花，管它作甚！」宝玉挥手打发走报信的小丫鬟，反手掩紧潇湘馆雕花木门，神色竟是前所未有的清明沉定。\n\n"
            "紫鹃端着热茶站在灯影里，犹豫再三，终究扑通一声跪在脚踏边：「二爷！姑娘身子禁不起折腾了！前几日我去太太院里回话，听见周瑞家的和来旺媳妇咬耳朵，说如今府里外头亏空厉害，老太太又病着，太太一心想促成『金玉良缘』，甚至私下已去探过薛姨妈的口风！」\n\n"
            "黛玉闻言，身子微微一颤，手指死死攥紧榻边锦褥，脸色白得几乎与月白袄裙融成一片。她强忍着不让咳嗽作声，半晌才轻声道：「紫鹃，休得胡说。父母之命、媒妁之言，我本是客居之人，原没有什么可争的……」\n\n"
            "「谁说你是客居之人？」宝玉一步跨到榻前，顺手折下窗瓶里一枝青翠湘竹，举在烛火前，「妹妹，前些年我只顾着哄你开心，以为只要躲在这大观园里，咱们便能一辈子写诗听雨。可如今二姐姐的事叫我彻底醒了——这府里的规矩与银钱，真到了急眼的时候，是谁也靠不住的！」\n\n"
            "他把那枝青竹一分为二，将半截递入黛玉掌心，又郑重对紫鹃道：「从今夜起，你替我留心暖阁和王夫人院里的一举一动。若真有人想借老太太的病行那偷梁换柱之计，咱们不必在这里等死。姑苏林家旧宅尚有几亩薄田，探春妹妹近来与江南盐道旧友有书信往来——大不了，我丢了这劳什子富贵闲人，陪妹妹乘船南归！」\n\n"
            "黛玉握着那截尚带清香的青竹，眼底积郁数月的死气竟散去大半，泪光中透出一抹极罕见的决然：「若真有那一日……宝玉，只要你不悔，我便敢随你走。」\n\n"
            "只是两人都未曾察觉，院墙外细雨迷蒙中，一个打着油纸伞的婆子身影一闪而过，悄无声息朝贾母上房去了。"
        ),
        summary="宝玉与黛玉折竹为盟，誓不向「金玉良缘」低头，嘱托紫鹃盯紧内宅风声，提前筹谋江南退路。",
        media=_media("/static/theater/scene-honglou-xiaoxiang.jpg"),
        ambience_preset="rain_night",
        consequence_notices=[
            "林黛玉 信任 +20（生死相托，心病稍解）",
            "紫鹃已成内应，暗中盯防暖阁动向",
        ],
        relationships=[
            StoryRelationshipState(character_name="林黛玉", trust=4, tension=2, mood="折竹为盟，愿共生死"),
            StoryRelationshipState(character_name="薛宝钗", trust=0, tension=3, mood="微闻风声，退守礼法"),
            StoryRelationshipState(character_name="贾探春", trust=2, tension=3, mood="暗助舟车，成全木石"),
            StoryRelationshipState(character_name="王熙凤", trust=-1, tension=7, mood="得知密誓，急推掉包"),
        ],
        clues=[clue_autumn_poem, clue_handkerchief],
        choices=[
            StoryChoiceOption(
                id="hl_82p_to_swap",
                title="三日后夜探暖阁：截获紫鹃急报的掉包密计",
                tone_tag="暗战交锋 · 破局关键",
                emotional_direction="依约接应紫鹃，当场揭穿凤姐的偷梁换柱之计。",
                character_focus=["贾宝玉", "林黛玉"],
                hook_excerpt="紫鹃满面惊惶冲出角门：「二爷！凤奶奶定在腊月初八掉包成亲，还要提前封住潇湘馆消息！」",
                consequences=["获得关键人证《凤姐掉包密计风声》", "可解锁佳结局《潇湘泛舟，南归烟雨》"],
                preview_image_url="/static/theater/scene-honglou-yihong.jpg",
                child_node_ids=["node_hl_83_swap_plot"],
            ),
            StoryChoiceOption(
                id="hl_82p_to_taixu",
                title="孤灯守夜入幻梦：警幻仙姑示警抄家大劫",
                tone_tag="宿命梦兆 · 大厦将倾",
                emotional_direction="在潇湘馆外枯坐守夜，恍惚坠入太虚幻境，预见抄家与飞雪终局。",
                character_focus=["贾宝玉", "林黛玉"],
                hook_excerpt="风雪扑面而来，远方响起抄检铁甲之声，仙姑指着空册叹道：「纵逃得过掉包，逃得过大厦将倾么？」",
                consequences=["获得隐藏钥匙《太虚判词真解》", "可解锁真结局《白茫茫大地真干净》"],
                preview_image_url="/static/theater/scene-honglou-taixu.jpg",
                child_node_ids=["node_hl_83_imperial_edict"],
            ),
        ],
    )

    node_82_sun_debt = StoryBranchNode(
        node_id="node_hl_82_sun_debt",
        parent_id="node_hl_81_ziling",
        choice_id="hl_ziling_to_debt",
        choice_title="随探春赴秋爽斋：连夜核对库房旧契",
        chapter_number=82,
        title="第八十二回 · 秋爽斋彻夜理旧账",
        chapter_subtitle="探春剑胆断乱麻 · 宝钗明哲劝守成",
        branch_label="第 82 回 · 兴革谋断",
        status="completed",
        text=(
            "第八十二回 秋爽斋三姝核旧契 荣国府百孔露冰山\n\n"
            "秋爽斋三间阔朗大屋里，花梨大案上摊满了泛黄的库房档册。探春挽起水红袖口，提笔在宣纸上飞快勾画，眉宇间竟有几分男儿般的英气；宝钗坐在一旁替她研墨理页，时不时轻声提醒几处官场忌讳。\n\n"
            "直到三更梆子敲过，探春终于把两张借据抄本并排按在灯下，冷声道：「果然不出司棋所料！癸丑年大老爷替孙家垫付大同军马草料银，原是三千两实银，后来孙绍祖拿空头粮票抵了一半，反倒把余数翻作五千两高利私债！这还不算——外头那些印子钱庄子，竟有两家是借着咱们荣府名头放出去的。」\n\n"
            "宝玉看着那白纸黑字的《孙府五千两旧借据抄本》，心头又怒又痛：「有了这张真契抄本，明日我就去孙府，把二姐姐接回来！看他孙绍祖还敢不敢口口声声说买了咱们姐姐！」\n\n"
            "宝钗连忙放下茶盏，按住那叠纸卷，语气温婉却字字如钉：「宝兄弟万万不可硬闯。孙绍祖如今走的是兵部与忠顺王府的门路，你一个人拎着抄本打上门去，他只要倒打一耙说荣府私匿官银、纵子行凶，连累的是老爷和合家老小。」\n\n"
            "「宝姐姐顾虑得周全，」探春起身走到窗前，望着浓黑夜色，目光却冷得像霜，「硬闯确实下策。可咱们手里有真契，又有大观园这些年积下的几处庄田暗产。若趁御史台的折子还没递到御前，先请北静王作个中人，把外头放债的暗线一刀斩断、主动缴还官项，再由北静王出面压孙绍祖签下和离书——虽会损去荣府大半浮华体面，却能救回二姐姐，更保住合家不被抄没！」\n\n"
            "宝钗微微动容，望向宝玉：「这是破釜沉舟之法，须得有人去求北静王、有人稳住老太太，更须有人甘愿忍下族里长辈的斥责。宝兄弟，你是选随探春妹妹走这步棋，还是咽不下这口气、亲闯孙府救迎春，抑或去查清楚内宅里凤姐姐正替你安排的亲事？」"
        ),
        summary="秋爽斋彻夜核账，探春查实孙绍祖伪造五千两欠契与荣府外债危局，提出请北静王斡旋、清账断尾救迎春的大计。",
        media=_media("/static/theater/scene-honglou-ziling.jpg"),
        ambience_preset="teahouse_ember",
        consequence_notices=[
            "获得关键物证：孙府五千两旧借据抄本",
            "贾探春 信任 +25，薛宝钗 信任 +15",
        ],
        relationships=[
            StoryRelationshipState(character_name="林黛玉", trust=2, tension=3, mood="闻宝玉奔走救妹，暗生敬慰"),
            StoryRelationshipState(character_name="薛宝钗", trust=2, tension=2, mood="佩服探春魄力，愿助筹措"),
            StoryRelationshipState(character_name="贾探春", trust=4, tension=2, mood="运筹帷幄，托付重任"),
            StoryRelationshipState(character_name="王熙凤", trust=0, tension=6, mood="知账本已露，心生怯意"),
        ],
        clues=[clue_hairpin, clue_pawn_ledger, clue_debt_contract],
        choices=[
            StoryChoiceOption(
                id="hl_82d_to_reform",
                title="依探春大计：密访北静王，清账断尾救迎春",
                tone_tag="隐结局路线 · 残园存火",
                emotional_direction="携《孙府旧借据抄本》与《亏空暗册》夜访北静王府，以断腕之志替迎春和离、保荣府免于抄家。",
                character_focus=["贾宝玉", "薛宝钗"],
                hook_excerpt="北静王水溶展阅旧契，长叹一声：「荣府诸君之中，竟是三姑娘与宝玉先见此劫！」",
                consequences=["直抵隐结局《探春擎天，残园存火》", "迎春得以生还，荣府保住诗书微火"],
                required_clue_ids=["hl_clue_debt_contract"],
                is_secret=True,
                preview_image_url="/static/theater/scene-honglou-ziling.jpg",
                child_node_ids=["node_hl_85_good_reform"],
            ),
            StoryChoiceOption(
                id="hl_82d_to_rescue",
                title="血气难平：携冷剑与旧契孤车直闯孙府",
                tone_tag="高风险冲突 · 孤勇闯狼穴",
                emotional_direction="不待斡旋，连夜携柳湘莲旧赠冷剑直闯孙府当众质问孙绍祖。",
                character_focus=["贾宝玉", "薛宝钗"],
                hook_excerpt="孙府大门朱漆森严，宝玉一脚踹开垂花门：「孙绍祖！出来看看你涂改的五千两假契！」",
                consequences=["当众撕破孙家伪装", "但可能激怒忠顺王府，引爆抄家祸端"],
                preview_image_url="/static/theater/scene-honglou-ziling.jpg",
                child_node_ids=["node_hl_83_rescue_yingchun"],
            ),
            StoryChoiceOption(
                id="hl_82d_to_swap",
                title="忽闻暖阁风声：先回内宅查明掉包婚事",
                tone_tag="内宅暗局 · 情义两难",
                emotional_direction="紫鹃冒雨送来急信，称凤姐正于贾母暖阁密议掉包成亲，必须火速回园应对。",
                character_focus=["贾宝玉", "林黛玉"],
                hook_excerpt="外患未平，内宅已起惊雷——紫鹃信中只有八个字：「腊月掉包，速救林姑娘！」",
                consequences=["获得人证《凤姐掉包密计风声》", "切入掉包暗局终极抉择"],
                preview_image_url="/static/theater/scene-honglou-yihong.jpg",
                child_node_ids=["node_hl_83_swap_plot"],
            ),
        ],
    )

    # ── Chapter 83: Three Pivotal Crisis Nodes ────────────────────────────────
    node_83_swap_plot = StoryBranchNode(
        node_id="node_hl_83_swap_plot",
        parent_id="node_hl_82_begonia",
        choice_id="hl_82b_to_swap",
        choice_title="潜赴贾母暖阁外：探听「冲喜」秘计",
        chapter_number=83,
        title="第八十三回 · 暖阁掉包风声漏",
        chapter_subtitle="雪下红灯藏奇谋 · 木石金玉决生死",
        branch_label="第 83 回 · 掉包惊变",
        status="completed",
        text=(
            "第八十三回 王熙凤密献掉包计 痴宝玉雪夜决去留\n\n"
            "入冬第一场细雪悄无声息落满荣国府琉璃瓦时，贾母上房暖阁里正炭火融融。宝玉借着送安神药的由头行至回廊转角，恰好撞见紫鹃脸色惨白地贴在后窗根下，一把将他拽进假山阴影里。\n\n"
            "「二爷别出声！」紫鹃眼泪滚烫，声音压得像针尖，「方才老太太晕过一回，大夫说须得办件大喜事冲一冲。太太本要提宝姑娘，可怕你闹得天翻地覆，凤奶奶便献了个『掉包儿』的毒计——先哄你说娶的是林姑娘，待花轿抬进门、盖头挑开时，里头坐的却是宝姐姐！还要吩咐下去，那几日把潇湘馆前后门都拦着，不许漏半点风声给姑娘！」\n\n"
            "宝玉只觉脑子里「嗡」的一声，仿佛整座大观园的亭台楼阁都在雪夜里轰然倾塌。他扶着冰冷的太湖石站了许久，竟没有像往常那样疯傻摔玉，反倒缓缓吐出一口白气，眼神亮得惊人。\n\n"
            "「好个掉包计……」宝玉轻声念着，手指抚过怀里那方《旧题诗二尺绢帕》，「他们以为我还是那个只会哭闹的傻子。若是按他们说的办，林妹妹在潇湘馆里听见唢呐鼓乐，岂不要生生哭断了气？」\n\n"
            "便在此时，廊外传出一阵沉重的马靴脚步声，紧接着是林之孝家的压低声音急报：「老爷从宫里回来了，脸色铁青，说贤德妃娘娘怕是熬不过今冬，外头忠顺王府又参了大老爷一本……」\n\n"
            "内宅的掉包红轿，外朝的抄家寒风，竟在这一夜齐齐压了下来。\n"
            "宝玉攥紧手中信物，面前只剩三条路：趁雪夜尚未封门，凭旧帕与紫鹃掩护，携黛玉乘舟南归姑苏；或咬牙忍痛顺从长辈，与宝钗完婚以暂保残局；又或者，先回房再入太虚幻境，看破这一场荣华大梦的最终去处。"
        ),
        summary="紫鹃冒死探得凤姐「掉包成亲」密计，同夜传出元妃病危与外朝参奏风声，宝玉站在木石私奔、金玉完婚与太虚醒悟的三岔口。",
        media=_media("/static/theater/scene-honglou-yihong.jpg"),
        ambience_preset="rain_night",
        consequence_notices=[
            "获得关键人证：凤姐「掉包成亲」密计风声",
            "终局临近：所有前期信物与羁绊都将决定大观园最终归宿",
        ],
        relationships=[
            StoryRelationshipState(character_name="林黛玉", trust=4, tension=4, mood="命悬一线，唯系宝玉一念"),
            StoryRelationshipState(character_name="薛宝钗", trust=1, tension=5, mood="身不由己，默守金锁礼教"),
            StoryRelationshipState(character_name="贾探春", trust=2, tension=4, mood="暗备南下渡船，留一线生机"),
            StoryRelationshipState(character_name="王熙凤", trust=-1, tension=8, mood="机关算尽，反误卿卿性命"),
        ],
        clues=[clue_autumn_poem, clue_handkerchief, clue_swap_plot],
        choices=[
            StoryChoiceOption(
                id="hl_83s_to_good_south",
                title="✦ 携旧帕破掉包：趁雪夜护黛玉泛舟南归",
                tone_tag="佳结局 · 木石生还",
                emotional_direction="凭《旧题诗绢帕》与《掉包秘计风声》，借探春暗备的江南商船，在腊月封门前携黛玉远离是非。",
                character_focus=["贾宝玉", "林黛玉"],
                hook_excerpt="雪夜秦淮渡口，灯火微明，黛玉紧握宝玉之手回头望了一眼京城灯火，终随孤舟隐入江南烟雨……",
                consequences=["达成佳结局《潇湘泛舟，南归烟雨》", "林黛玉免于泪尽而亡"],
                required_clue_ids=["hl_clue_handkerchief", "hl_clue_swap_plot"],
                is_secret=True,
                preview_image_url="/static/theater/scene-honglou-xiaoxiang.jpg",
                child_node_ids=["node_hl_85_good_south"],
            ),
            StoryChoiceOption(
                id="hl_83s_to_normal_gold",
                title="忍痛顺从贾母：红烛高堂成金玉之盟",
                tone_tag="常结局 · 齐眉意难平",
                emotional_direction="念及贾母垂危与家族体面，强压心碎步入喜堂，与宝钗举案齐眉却永留遗憾。",
                character_focus=["贾宝玉", "薛宝钗"],
                hook_excerpt="洞房红烛泪滴到天明，挑开盖头那一刻，宝玉只听见潇湘馆方向传来一声极轻的竹裂声……",
                consequences=["达成常结局《齐眉举案，意难平》", "保留古典悲剧余韵"],
                preview_image_url="/static/theater/scene-honglou-yihong.jpg",
                child_node_ids=["node_hl_85_normal_gold"],
            ),
            StoryChoiceOption(
                id="hl_83s_to_taixu",
                title="先入太虚观真局：再决雪夜归途",
                tone_tag="真结局前奏 · 梦醒尘寰",
                emotional_direction="在风暴落顶前夕闭目入梦，再见警幻仙姑与十二钗判词，直通真结局。",
                character_focus=["贾宝玉", "林黛玉"],
                hook_excerpt="红尘闹剧至此方显全貌，太虚幻境白玉牌坊在漫天大雪中徐徐洞开……",
                consequences=["获得《太虚判词真解》", "可解锁真结局《白茫茫大地真干净》"],
                preview_image_url="/static/theater/scene-honglou-taixu.jpg",
                child_node_ids=["node_hl_83_imperial_edict"],
            ),
        ],
    )

    node_83_imperial_edict = StoryBranchNode(
        node_id="node_hl_83_imperial_edict",
        parent_id="node_hl_82_begonia",
        choice_id="hl_82b_to_taixu",
        choice_title="握玉入梦：重游太虚幻境求破劫真解",
        chapter_number=83,
        title="第八十三回 · 重游太虚见判词",
        chapter_subtitle="雪梅牌坊照尘梦 · 锦衣封门惊残宵",
        branch_label="第 83 回 · 太虚醒梦",
        status="completed",
        text=(
            "第八十三回 重游太虚悟判词 锦衣雪夜围荣宁\n\n"
            "宝玉握着那块晦暗无光的通灵宝玉，靠在梨花木榻上沉沉睡去。恍惚间，一阵冷梅幽香拂面而来，眼前不再是怡红院的碧纱橱，而是云雾翻涌、白雪纷飞的一座汉白玉牌坊。坊额上「太虚幻境」四个大字清冷如霜，两边石联仍旧是那副旧句：\n"
            "「假作真时真亦假，无为有处有还无。」\n\n"
            "一枝红梅横斜于雪雾之中，警幻仙姑缓步而出，手中捧着一卷已翻至末页的《金陵十二钗》正册，神色慈悲而寂寥。\n\n"
            "「顽石归来，」仙姑轻叹，「当日你只看了玉带林中挂、金簪雪里埋，却不信繁华终有一散。如今迎春遭劫、元妃将逝、潇湘泪尽，锦衣卫的马蹄已在宁荣街外三里处停着。你问我如何破劫——世间大梦，岂有不醒之理？」\n\n"
            "话音一落，仙姑袖袍轻拂，十二钗正册最后一页在雪光中徐徐展开，只剩两行银钩铁画般的朱批：\n"
            "「好一似食尽鸟投林，落了片白茫茫大地真干净。」\n\n"
            "便在此时，远处骤然响起一阵震天动地的铁锁撞门声！宝玉猛然惊醒，额头冷汗涔涔——窗外不知何时已是大雪倾城，宁荣街方向火把映红了半边雪夜，无数甲士高举封条涌入荣国府大门，哭喊声、瓷器碎裂声响彻夜空！\n\n"
            "通灵宝玉竟在此时重新透出一缕清澈微光。宝玉站在满地飘雪的廊下，胸中万丈尘嚣忽然散得一干二净。他知道，这一场锦绣富贵梦，终于到了落幕的时辰。"
        ),
        summary="宝玉梦入太虚幻境重见警幻仙姑与末页判词，醒来正逢大雪倾城、锦衣卫查抄荣宁二府，彻底洞彻尘世兴衰。",
        media=_media("/static/theater/scene-honglou-taixu.jpg"),
        ambience_preset="river_fog",
        consequence_notices=[
            "获得隐藏真结局钥匙：太虚幻境十二钗判词真解",
            "荣宁二府遭抄检，大雪封城，终局已至",
        ],
        relationships=[
            StoryRelationshipState(character_name="林黛玉", trust=4, tension=1, mood="魂归离恨，诗魂永存"),
            StoryRelationshipState(character_name="薛宝钗", trust=2, tension=2, mood="守节持家，雪夜静候"),
            StoryRelationshipState(character_name="贾探春", trust=3, tension=2, mood="远帆未归，心系故园"),
            StoryRelationshipState(character_name="王熙凤", trust=0, tension=3, mood="机关算尽，一病难起"),
        ],
        clues=[clue_autumn_poem, clue_handkerchief, clue_dim_jade, clue_taixu_scroll],
        choices=[
            StoryChoiceOption(
                id="hl_83i_to_true_snow",
                title="✦ 披红氅赤足入雪：赴江岸渡口拜别尘缘",
                tone_tag="真结局 · 白茫茫大地真干净",
                emotional_direction="携《太虚判词真解》与黛玉诗稿，大雪纷飞中披大红猩猩毡斗篷拜别贾政，随一僧一道归大荒。",
                character_focus=["贾宝玉", "林黛玉"],
                hook_excerpt="苍茫大雪中，一袭大红斗篷光头赤足立于渡口船头，向岸边老父四拜而去……",
                consequences=["解锁最高规格真结局《白茫茫大地真干净》", "完美呼应曹雪芹前八十回伏笔"],
                required_clue_ids=["hl_clue_taixu_scroll"],
                is_secret=True,
                preview_image_url="/static/theater/scene-honglou-snow.jpg",
                child_node_ids=["node_hl_85_true_snow"],
            ),
            StoryChoiceOption(
                id="hl_83i_to_normal_gold",
                title="留守残园负俗缘：陪宝钗共度抄家寒冬",
                tone_tag="常结局 · 寒窑守节",
                emotional_direction="不忍抛下老母与宝钗，收起出世之念留在残破旧宅中相濡以沫。",
                character_focus=["贾宝玉", "薛宝钗"],
                hook_excerpt="繁华落尽，唯有衡芜苑那盏素灯还亮着，宝钗端来一碗热粥：「既是夫妻，便一同熬过去罢。」",
                consequences=["达成常结局《齐眉举案，意难平》"],
                preview_image_url="/static/theater/scene-honglou-yihong.jpg",
                child_node_ids=["node_hl_85_normal_gold"],
            ),
        ],
    )

    node_83_rescue_yingchun = StoryBranchNode(
        node_id="node_hl_83_rescue_yingchun",
        parent_id="node_hl_82_sun_debt",
        choice_id="hl_82d_to_rescue",
        choice_title="血气难平：携冷剑与旧契孤车直闯孙府",
        chapter_number=83,
        title="第八十三回 · 孤车夜闯中山狼",
        chapter_subtitle="当堂亮契救迎春 · 祸起忠顺引风雷",
        branch_label="第 83 回 · 孤勇闯府",
        status="completed",
        text=(
            "第八十三回 贾宝玉孤车闯孙府 孙绍祖反噬引祸端\n\n"
            "宝玉终究咽不下那口气。次日黄昏，他趁贾政尚未下衙，只带茗烟一人，怀揣《孙府五千两旧借据抄本》与柳湘莲早年留赠的冷铁鸳鸯剑，乘一乘青呢小车直抵孙府大门。\n\n"
            "孙府门房素日惯看荣府脸色，不防宝玉竟敢横冲直撞，一路闯至后宅穿堂。正听见里间传来瓷碗摔碎的脆响，迎春披散着头发缩在廊柱边，袖口一道新添的紫红鞭痕触目惊心。\n\n"
            "「孙绍祖！」宝玉目眦欲裂，拔出半截冷剑横在迎春身前，将那张抄本重重拍在八仙桌上，「你口口声声说大老爷使了你五千两银子！这上面癸丑年大同军马草料账清清楚楚，实银不过三千，你拿空头粮票做假契，还敢折磨咱们家二姐姐！」\n\n"
            "孙绍祖醉眼惺忪，先是一怔，旋即狞笑拍案：「好！好一个荣国府的衔玉公子！持械闯我朝廷武官内宅，还敢替你大老爷翻大同官银的旧案？来人！不必拦他，且放他把话喊大声些——明日一早，我便连着这张抄本，一并呈给忠顺王爷和都察院瞧瞧，看看是谁先掉脑袋！」\n\n"
            "宝玉心头猛地一沉，这才想起宝钗昨夜那句劝诫。虽借着一阵混乱硬将惊魂未定的迎春扶上青呢车送回荣府，可才到宁荣街口，便见两骑黑衣快马自忠顺王府方向疾驰而来，杀气凛然……"
        ),
        summary="宝玉孤身持剑闯孙府救回迎春，却打草惊蛇被孙绍祖反咬呈告忠顺王府，荣国府立陷灭顶危机。",
        media=_media("/static/theater/scene-honglou-ziling.jpg"),
        ambience_preset="teahouse_ember",
        consequence_notices=[
            "迎春暂离狼穴，但忠顺王府已得参奏铁柄",
            "王熙凤与贾政震怒，危局骤然引爆",
        ],
        relationships=[
            StoryRelationshipState(character_name="林黛玉", trust=2, tension=6, mood="闻变吐血，忧急攻心"),
            StoryRelationshipState(character_name="薛宝钗", trust=0, tension=6, mood="叹其莽撞，勉力周旋"),
            StoryRelationshipState(character_name="贾探春", trust=2, tension=6, mood="急赴北静王府求援"),
            StoryRelationshipState(character_name="王熙凤", trust=-1, tension=9, mood="大祸临头，束手无策"),
        ],
        clues=[clue_hairpin, clue_debt_contract],
        choices=[
            StoryChoiceOption(
                id="hl_83r_to_bad",
                title="硬扛家法与参奏：枯坐怡红院迎风暴落顶",
                tone_tag="悲结局 · 玉碎荒庭",
                emotional_direction="无力回天之际枯坐院中，终迎锦衣封门与潇湘香消玉殒。",
                character_focus=["贾宝玉", "林黛玉"],
                hook_excerpt="封门那夜大雪如铅，潇湘馆的灯火终于灭了，只剩一地枯棠残雪……",
                consequences=["达成悲结局《枯棠泣血，玉碎荒庭》"],
                preview_image_url="/static/theater/scene-honglou-taixu.jpg",
                child_node_ids=["node_hl_85_bad_ashes"],
            ),
            StoryChoiceOption(
                id="hl_83r_to_taixu",
                title="危急时刻重入太虚：借醒悟换一线清明",
                tone_tag="悬崖转机 · 梦醒归真",
                emotional_direction="在狱神庙寒夜中紧握通灵宝玉，于太虚幻境中勘破世情真谛。",
                character_focus=["贾宝玉", "林黛玉"],
                hook_excerpt="万念俱灰之际，通灵宝玉竟在寒夜中重放清光，引领残魂再登太虚……",
                consequences=["获得《太虚判词真解》", "仍可转向真结局《白茫茫大地真干净》"],
                preview_image_url="/static/theater/scene-honglou-taixu.jpg",
                child_node_ids=["node_hl_83_imperial_edict"],
            ),
        ],
    )

    # ── Chapter 85: Five Multi-Tier Endings ───────────────────────────────────
    node_85_true_snow = StoryBranchNode(
        node_id="node_hl_85_true_snow",
        parent_id="node_hl_83_imperial_edict",
        choice_id="hl_83i_to_true_snow",
        choice_title="✦ 披红氅赤足入雪：赴江岸渡口拜别尘缘",
        chapter_number=85,
        title="第八十五回 · 白茫茫大地真干净",
        chapter_subtitle="真结局 · 大红猩猩毡雪夜拜父 · 顽石归大荒",
        branch_label="★ 真结局 · 白茫茫大地真干净",
        status="completed",
        text=(
            "第八十五回 寒江雪夜拜严父 顽石飘然归大荒\n\n"
            "腊月的雪，一连下了三天三夜，把整座京城与宁荣街昔日的雕梁画栋，全埋进一片无边无际的素白里。\n\n"
            "荣国府抄检过后，虽蒙北静王与朝中旧友暗中周旋，免了满门流放之罪，可那座曾经烈火烹油的大观园，终究是曲终人散。迎春在庵堂清修终老，探春远嫁海疆未归，凤姐病殁荒院；而潇湘馆里，林黛玉在落雪前夜含泪合眼，临去前唯把那册《秋窗风雨夕》残稿与二尺旧绢帕，嘱紫鹃封入青竹匣中，留给懂它的人。\n\n"
            "这日傍晚，贾政奉旨南下公干，官船泊在毘陵驿江岸。雪越下越大，江天一色，苍茫无际。贾政独坐船头听雪，忽见雪雾深处走来一人——\n"
            "光着头，赤着脚，身上披着一领大红猩猩毡斗篷，在无边白雪与墨灰长天之间，红得像一滴未干的尘世朱砂。\n\n"
            "贾政定睛一看，浑身剧震，失声唤道：「可是宝玉？」\n\n"
            "那人并不言语，只对着官船方向，在厚雪里端端正正磕了四个头。眉宇间早已没了往日的痴缠哀怨，只余一片澄澈宁静的雪光。拜罢，左右雪雾中徐徐走出一位癞头和尚与一位跛足道人，一左一右挟着他缓步往江岸孤舟行去。\n\n"
            "雪风里，隐约飘来几句苍凉辽阔的歌声：\n"
            "「我所居兮，青埂之峰；我所游兮，鸿蒙太空。谁与我逝兮，吾谁与从？渺渺茫茫兮，归彼大荒……」\n\n"
            "贾政踉跄奔下跳板追去，雪地上却早已没了脚印，唯剩一只青竹诗匣安静躺在梅枝下。抬头四望，天地间只落了片白茫茫大地，真干净。"
        ),
        summary="荣宁二府终归繁华落尽，黛玉诗稿长存人间；雪夜渡口，宝玉披大红猩猩毡赤足拜别贾政，随一僧一道归返大荒青埂峰。",
        media=_media("/static/theater/scene-honglou-snow.jpg"),
        ambience_preset="dawn_tension",
        consequence_notices=["★ 已解锁真结局：白茫茫大地真干净（原著精神终局）"],
        relationships=[
            StoryRelationshipState(character_name="林黛玉", trust=5, tension=0, mood="泪尽归天，诗魂千古"),
            StoryRelationshipState(character_name="薛宝钗", trust=2, tension=1, mood="独守寒灯，终明痴顽"),
            StoryRelationshipState(character_name="贾探春", trust=3, tension=1, mood="远望中原，泪洒海天"),
            StoryRelationshipState(character_name="王熙凤", trust=0, tension=1, mood="一世聪明，尽付残雪"),
        ],
        clues=[clue_autumn_poem, clue_handkerchief, clue_dim_jade, clue_taixu_scroll],
        ending=StoryEndingInfo(
            ending_code="hl_ending_true_snow",
            title="白茫茫大地真干净",
            tier="true",
            epilogue="从紫菱洲残荷到太虚幻境，再到雪夜渡口一袭大红猩猩毡。你完整走完了曹雪芹草蛇灰线的宿命闭环——繁华虽散，真情与诗稿永留人间。",
        ),
        choices=[
            StoryChoiceOption(
                id="hl_end_true_next",
                title="续写外传 · 青埂峰下重逢绛珠魂",
                tone_tag="番外延续 · 太虚再续",
                emotional_direction="以大荒青埂峰为起点，续写顽石归位后重遇绛珠仙草的诗意尾声。",
                character_focus=["贾宝玉", "林黛玉"],
                hook_excerpt="青埂峰下雪霁天晴，那株曾受甘露灌溉的绛珠草，正迎着初阳舒展新叶……",
                consequences=["开启第八十六回番外续写"],
                preview_image_url="/static/theater/scene-honglou-taixu.jpg",
            ),
        ],
    )

    node_85_good_south = StoryBranchNode(
        node_id="node_hl_85_good_south",
        parent_id="node_hl_83_swap_plot",
        choice_id="hl_83s_to_good_south",
        choice_title="✦ 携旧帕破掉包：趁雪夜护黛玉泛舟南归",
        chapter_number=85,
        title="第八十五回 · 潇湘泛舟，南归烟雨",
        chapter_subtitle="佳结局 · 识破奇谋弃浮名 · 姑苏灯火伴诗书",
        branch_label="✦ 佳结局 · 潇湘南归",
        status="completed",
        text=(
            "第八十五回 破掉包雪夜离朱门 泛扁舟烟雨归姑苏\n\n"
            "腊月初七三更，荣国府喜堂尚未张灯，后角门已悄无声息开了一道缝。探春派来的心腹婆子提着一盏防风羊角灯立在雪巷里，见宝玉扶着裹紧狐裘的黛玉、带着紫鹃与雪雁行出来，二话不说，便引着四人直奔通州运河码头。\n\n"
            "「二哥哥，这一去便再不是锦衣玉食的荣府公子了，」探春亲自送至船头，将一包细软与江南旧宅地契塞进紫鹃手里，眼圈微红却笑着道，「可比困在这座即将坍塌的大牢里强百倍。林姐姐的病多半是郁结所致，回了姑苏水土，好生调养，定能康健。」\n\n"
            "黛玉隔着船帘望见探春孤挺的身影，泪珠滚落，却终于不再是昔日那种绝望的泣血之泪。她紧紧握住宝玉温热的掌心，轻声道：「三妹妹保重。等江南春暖，我抄一册新诗寄你。」\n\n"
            "竹篙一点，乌篷船缓缓离岸，没入茫茫夜雪与运河水雾之中。身后京城的朱门高墙、金玉算计与锦衣风波，渐渐被抛在千里之外。\n\n"
            "翌年暮春，姑苏城外一处临水小院里，几竿新翠湘竹摇曳在烟雨中。案头摊着新补完的《秋窗风雨夕》，旁边压着那方泛黄的二尺旧绢帕。黛玉病容渐褪，正含笑听宝玉念着新写就的江南小词——原来世间最难得的，不是烈火烹油的泼天富贵，而是风雪未至时，敢为所爱弃去虚名的那一念清醒。"
        ),
        summary="宝玉凭旧帕与紫鹃密报识破掉包奇谋，在探春暗助下携黛玉乘舟南归姑苏，从此隐于江南烟雨，终成木石前盟。",
        media=_media("/static/theater/scene-honglou-xiaoxiang.jpg"),
        ambience_preset="rain_night",
        consequence_notices=["✦ 已解锁佳结局：潇湘泛舟，南归烟雨（木石圆满线）"],
        relationships=[
            StoryRelationshipState(character_name="林黛玉", trust=5, tension=0, mood="烟雨江南，病愈心安"),
            StoryRelationshipState(character_name="薛宝钗", trust=1, tension=1, mood="闻其远去，暗叹缘法"),
            StoryRelationshipState(character_name="贾探春", trust=4, tension=2, mood="成全知己，尺素常通"),
            StoryRelationshipState(character_name="王熙凤", trust=-1, tension=4, mood="奇谋落空，徒留长叹"),
        ],
        clues=[clue_autumn_poem, clue_handkerchief, clue_swap_plot],
        ending=StoryEndingInfo(
            ending_code="hl_ending_good_south",
            title="潇湘泛舟，南归烟雨",
            tier="good",
            epilogue="你在掉包成亲与抄家风暴落顶之前，用清醒与担当改写了木石前盟的悲剧。从此姑苏烟雨竹窗下，不再只有孤灯残泪。",
        ),
        choices=[
            StoryChoiceOption(
                id="hl_end_south_next",
                title="续写江南新篇 · 姑苏竹院迎故人来访",
                tone_tag="江南续篇 · 温馨余韵",
                emotional_direction="续写数年后探春海船途经江南，与宝玉、黛玉在姑苏竹院重逢煮茶论诗。",
                character_focus=["贾宝玉", "林黛玉"],
                hook_excerpt="春雨落满青石巷，门环轻叩三声，紫鹃惊喜唤道：「姑娘快瞧，三姑娘的船到了！」",
                consequences=["开启江南后传续写"],
                preview_image_url="/static/theater/scene-honglou-xiaoxiang.jpg",
            ),
        ],
    )

    node_85_good_reform = StoryBranchNode(
        node_id="node_hl_85_good_reform",
        parent_id="node_hl_82_sun_debt",
        choice_id="hl_82d_to_reform",
        choice_title="依探春大计：密访北静王，清账断尾救迎春",
        chapter_number=85,
        title="第八十五回 · 探春擎天，残园存火",
        chapter_subtitle="隐结局 · 断腕清债免抄没 · 迎春和离归旧园",
        branch_label="✦ 隐结局 · 残园存火",
        status="completed",
        text=(
            "第八十五回 北静王斡旋断旧债 贾探春擎天保残园\n\n"
            "凭着《孙府五千两旧借据抄本》与平儿冒死送出的《荣府亏空暗册》，宝玉连夜叩开北静王府角门。水溶灯下细览两份铁证，沉吟良久，叹道：「世人皆道荣宁二府积重难返，不想府中竟还有三姑娘这般见识、宝玉这般担当。」\n\n"
            "不出十日，荣国府做了一件震动京城的大事：贾政在北静王与探春力谏下，主动上折自陈外头奴才放债失察之罪，变卖城外半数庄田与库房浮华珍玩，如数补足大同旧官项；同时由北静王府长史出面，拿着那张涂改过的五千两假契直抵孙府，逼得孙绍祖汗流浃背，当场画押签下和离书。\n\n"
            "那日午后，一顶素色青轿稳稳停在紫菱洲石桥前。迎春扶着绣橘的手走下轿来，虽清减了许多，眼里却重又有了活气。姊妹几个围在缀锦楼前哭作一团，连向来克制的宝钗也悄悄拭了眼角。\n\n"
            "这一番壮士断腕，让荣国府削去半爵、裁撤了大半奢靡排场，再不复往日「烈火烹油」的泼天声势。可当岁末风雪降临京城时，御史台的弹劾折子终究被压了下来，宁荣街朱门未贴封条，潇湘馆的青竹依旧在雪里挺立，大观园的诗社虽改了粗茶淡饭，却实实在在留住了合家性命与一脉书香微火。"
        ),
        summary="借北静王斡旋与真契铁证，荣府主动清账断尾免于抄家大祸，迎春成功和离归园，大观园虽退繁华却保住满门生机。",
        media=_media("/static/theater/scene-honglou-ziling.jpg"),
        ambience_preset="dawn_tension",
        consequence_notices=["✦ 已解锁隐结局：探春擎天，残园存火（兴革保族线）"],
        relationships=[
            StoryRelationshipState(character_name="林黛玉", trust=4, tension=1, mood="园中安稳，诗心渐舒"),
            StoryRelationshipState(character_name="薛宝钗", trust=4, tension=1, mood="赞叹明断，同守家业"),
            StoryRelationshipState(character_name="贾探春", trust=5, tension=0, mood="力挽狂澜，不负巾帼"),
            StoryRelationshipState(character_name="王熙凤", trust=1, tension=2, mood="卸下重担，愧服静养"),
        ],
        clues=[clue_hairpin, clue_pawn_ledger, clue_debt_contract],
        ending=StoryEndingInfo(
            ending_code="hl_ending_good_reform",
            title="探春擎天，残园存火",
            tier="good",
            epilogue="不是所有世家大族都只能坐待倾覆。你以证据与决断助探春斩断毒瘤、救回迎春，在寒冬里替大观园守住了一炉不灭的炭火。",
        ),
        choices=[
            StoryChoiceOption(
                id="hl_end_reform_next",
                title="续写新篇 · 重开海棠诗社，再议木石金玉",
                tone_tag="新园续章 · 众芳犹在",
                emotional_direction="迎春归园、抄家危机解除后，续写粗茶淡饭却真心相守的新大观园日常。",
                character_focus=["贾宝玉", "林黛玉"],
                hook_excerpt="次年春深，枯死的海棠竟真的抽出新枝，迎春亲手煮茶，请黛玉、宝钗与探春再开诗社……",
                consequences=["开启大观园新生续写"],
                preview_image_url="/static/theater/scene-honglou-xiaoxiang.jpg",
            ),
        ],
    )

    node_85_normal_gold = StoryBranchNode(
        node_id="node_hl_85_normal_gold",
        parent_id="node_hl_83_swap_plot",
        choice_id="hl_83s_to_normal_gold",
        choice_title="忍痛顺从贾母：红烛高堂成金玉之盟",
        chapter_number=85,
        title="第八十五回 · 齐眉举案，意难平",
        chapter_subtitle="常结局 · 空对山中高士雪 · 终忘不了寂寞林",
        branch_label="❖ 常结局 · 齐眉意难平",
        status="completed",
        text=(
            "第八十五回 洞房红烛空照影 衡芜雪夜意难平\n\n"
            "腊月初八那日，荣国府强撑着最后几分气派，挂起满廊红灯。宝玉望着榻上气息微弱、拉着自己手不肯放的贾母，终究没能把那句拒婚的话说出口。\n\n"
            "拜过天地，挑开大红盖头那一刻，烛光映出宝钗端庄清丽的眉眼。她没有一丝骄矜，只低声劝道：「夜深风寒，先喝口热茶罢。」屋里安安静静，礼数周全得挑不出半点错处。\n\n"
            "然而就在同一刻，远在园子西角的潇湘馆里，最后一缕残烛在风雪里悄然熄灭。第二日清晨，宝玉冲进竹林时，只见紫鹃红着眼跪在空榻前，炭盆里还余着半角未燃尽的诗笺灰烬。\n\n"
            "此后荣府虽借薛家银钱暂缓一时之急，却终究难挡世事沧桑。宝钗待宝玉敬重贤淑，夫妻举案齐眉，外人皆赞「金玉良缘」体面圆满。只有宝钗自己知道，每逢深秋雨夜，宝玉总会独自坐在廊下听竹声到天明，唇边反复念着那两句诗：\n"
            "「都道是金玉良姻，俺只念木石前盟。空对着，山中高士晶莹雪；终不忘，世外仙姝寂寞林。」"
        ),
        summary="宝玉为顾全贾母与家族体面与宝钗成婚，虽得举案齐眉，却眼睁睁错失潇湘木石，从此余生皆是意难平。",
        media=_media("/static/theater/scene-honglou-yihong.jpg"),
        ambience_preset="rain_night",
        consequence_notices=["❖ 已解锁常结局：齐眉举案，意难平"],
        relationships=[
            StoryRelationshipState(character_name="林黛玉", trust=2, tension=4, mood="香消潇湘，遗恨难平"),
            StoryRelationshipState(character_name="薛宝钗", trust=3, tension=2, mood="贤淑自持，深闺孤寒"),
            StoryRelationshipState(character_name="贾探春", trust=2, tension=3, mood="暗叹礼教，远走海天"),
            StoryRelationshipState(character_name="王熙凤", trust=0, tension=4, mood="成此一计，反添心病"),
        ],
        clues=[clue_autumn_poem, clue_swap_plot],
        ending=StoryEndingInfo(
            ending_code="hl_ending_normal_gold",
            title="齐眉举案，意难平",
            tier="normal",
            epilogue="纵然是举案齐眉，到底意难平。若你愿回到第八十一或八十三回改写抉择，木石前盟与大观园仍有别样归宿。",
        ),
        choices=[
            StoryChoiceOption(
                id="hl_end_gold_next",
                title="续写后章 · 科场秋闱后雪夜辞尘",
                tone_tag="延续原韵 · 宿命回归",
                emotional_direction="承接婚后寂寥光景，续写宝玉赴考中举后披红氅辞家出尘的苍凉终章。",
                character_focus=["贾宝玉", "薛宝钗"],
                hook_excerpt="秋闱放榜那日，中了第七名举人的贾宝玉却不见了踪影，只留一封家书在宝钗案前……",
                consequences=["继续推演后半生宿命"],
                preview_image_url="/static/theater/scene-honglou-snow.jpg",
            ),
        ],
    )

    node_85_bad_ashes = StoryBranchNode(
        node_id="node_hl_85_bad_ashes",
        parent_id="node_hl_83_rescue_yingchun",
        choice_id="hl_83r_to_bad",
        choice_title="硬扛家法与参奏：枯坐怡红院迎风暴落顶",
        chapter_number=85,
        title="第八十五回 · 枯棠泣血，玉碎荒庭",
        chapter_subtitle="悲结局 · 忠顺参奏封朱门 · 荒园残雪葬繁华",
        branch_label="✕ 悲结局 · 玉碎荒庭",
        status="completed",
        text=(
            "第八十五回 锦衣卫封门查荣宁 荒庭雪冷葬芳魂\n\n"
            "孙绍祖果然连夜将宝玉持械闯府与大同旧契一事递至忠顺王府。不过三日，宫中便传来贤德妃薨逝的丧钟，紧接着都察院与锦衣卫联袂而至，铁锁重重锁死了宁荣二府大门。\n\n"
            "抄检那夜风雪如刀。贾赦获罪发配，贾政急病晕厥，凤姐一跤跌在雪地里再也没能起身；连日惊惧交加的黛玉，在潇湘馆里听见外头抄检马蹄声，一口鲜血喷在月白衣襟上，竟连宝玉最后一面也未曾见到。\n\n"
            "待风波稍歇，宝玉从狱神庙被放回旧园时，怡红院早已门窗破落，那株反季开花的西府海棠被积雪压断了主干。他在冰冷的砖缝里寻回半截摔裂的通灵玉，望着满园荒草孤雪，竟连一滴眼泪也流不出来了。\n\n"
            "「早知今日……当初便该听探春与宝姐姐的劝，先断旧账，再护潇湘。」\n"
            "空荡荡的紫菱洲上，唯有北风卷着枯荷残雪，发出一声绵长凄凉的呜咽。"
        ),
        summary="孤勇闯府引爆忠顺王府参奏，荣宁二府一夜被抄，黛玉惊病离世，宝玉独对荒园残雪与碎玉长叹。",
        media=_media("/static/theater/scene-honglou-taixu.jpg"),
        ambience_preset="rain_night",
        consequence_notices=["✕ 已触发悲结局：枯棠泣血，玉碎荒庭（可在星图回溯第 81–83 回改写命运）"],
        relationships=[
            StoryRelationshipState(character_name="林黛玉", trust=2, tension=8, mood="惊病香消，抱恨终天"),
            StoryRelationshipState(character_name="薛宝钗", trust=0, tension=7, mood="家破人散，独叹无力"),
            StoryRelationshipState(character_name="贾探春", trust=2, tension=8, mood="悔未拦住，难挽狂澜"),
            StoryRelationshipState(character_name="王熙凤", trust=-1, tension=10, mood="病殁雪夜，万事皆休"),
        ],
        clues=[clue_hairpin, clue_debt_contract],
        ending=StoryEndingInfo(
            ending_code="hl_ending_bad_ashes",
            title="枯棠泣血，玉碎荒庭",
            tier="bad",
            epilogue="一腔孤勇难敌世家积弊与朝堂明枪。点击「世界线星图」回到第 81 或 82 回，改选探春理账或潇湘定盟，尚可扭转乾坤。",
        ),
        choices=[
            StoryChoiceOption(
                id="hl_end_bad_next",
                title="狱神庙外传 · 寒冬旧仆送炭，重寻生路",
                tone_tag="劫后余生 · 破境重来",
                emotional_direction="从荒园碎玉中重新振作，续写小红、茜雪与平儿雪中送炭的温情余章。",
                character_focus=["贾宝玉", "薛宝钗"],
                hook_excerpt="破败的庙门外，竟有两个熟悉的提篮身影踏雪而来……",
                consequences=["续写狱神庙后传"],
                preview_image_url="/static/theater/scene-honglou-snow.jpg",
            ),
        ],
    )

    nodes = {
        node.node_id: node
        for node in [
            node_root,
            node_81_xiaoxiang,
            node_81_ziling,
            node_81_fengjie,
            node_82_begonia,
            node_82_poem_oath,
            node_82_sun_debt,
            node_83_swap_plot,
            node_83_imperial_edict,
            node_83_rescue_yingchun,
            node_85_true_snow,
            node_85_good_south,
            node_85_good_reform,
            node_85_normal_gold,
            node_85_bad_ashes,
        ]
    }
    for node in nodes.values():
        node.source_run_id = source_run_id

    return StoryTree(
        tree_id=tree_id,
        work_title=work_title,
        source_filename=source_filename,
        root_node_id="root",
        active_node_id="root",
        visual_bible=visual_bible,
        nodes=nodes,
    )
