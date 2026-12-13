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


def build_rainy_night_complete_tree(
    *,
    tree_id: str,
    source_filename: str,
    source_text: str,
    showcase_excerpt: str,
    evaluation_summary: str,
    source_run_id: str,
) -> StoryTree:
    work_title = "雨夜追魂"
    visual_bible = VisualBible(
        art_style="东方悬疑武侠电影概念插画，青石城雨夜冷月、旧灯笼暖火与墨青劲装，写实电影颗粒感，无文字水印",
        palette="青灰湿石板、深墨青、冷月银白、灯火暗铜金",
        lighting="雨雾冷月轮廓光 + 室内摇曳豆灯暖光，高对比电影明暗",
        camera_language="16:9 宽银幕影游镜头，前景门框与雨帘营造纵深",
        negative_prompt="文字, 字幕, 水印, 现代服饰, 廉价光效, 多余手指",
        character_anchors=[
            CharacterVisualAnchor(
                name="沈照",
                appearance="清瘦沉静的年轻掌柜，眉峰微锁，眼底克制警觉，手里常拎一盏旧铜柄风灯",
                costume="深青粗布直裰外罩半湿油布短氅，袖口藏细刃",
                color_accent="深青与暗铜金",
                portrait_prompt="沈照，东方古风悬疑男主，手提旧风灯立于雨夜青石门廊下，沉静警觉，电影剧照半身像",
                portrait_url="/static/theater/portrait-shenzhao.jpg",
            ),
            CharacterVisualAnchor(
                name="苏晚",
                appearance="眉眼清冷、神色克制的女客卿，脸色微白却目光如刃",
                costume="墨青窄袖劲装，腰悬短刃，肩头带微湿雨痕",
                color_accent="墨青与冷银",
                portrait_prompt="苏晚，东方武侠女客卿，墨青劲装佩短刃，冷月微光映面，眼神复杂沉着，电影半身剧照",
                portrait_url="/static/theater/portrait-suwan.jpg",
            ),
            CharacterVisualAnchor(
                name="顾行舟",
                appearance="温雅世家公子皮相下藏着深重疲惫与城府，指节修长微紧",
                costume="月白长衫配暗纹玉带，立于窗影边缘半明半暗",
                color_accent="月白与阴影灰",
                portrait_prompt="顾行舟，月白长衫世家公子立于木窗阴影处，眉眼温润却透出戒备，电影半身剧照",
                portrait_url="/static/theater/portrait-guxingzhou.jpg",
            ),
        ],
    )

    # Shared Clues
    clue_button = StoryClueItem(
        clue_id="clue_bronze_button",
        name="顾字暗纹铜扣",
        category="物证",
        summary="义庄无名尸心口所得，背面除‘顾’字外另有一道极浅刮痕，实为黑旗营‘顾命’旧制联络扣。",
        acquired_at_node="root",
        is_key=True,
    )
    clue_jade = StoryClueItem(
        clue_id="clue_black_jade",
        name="双半黑玉之秘",
        category="隐秘",
        summary="沈、顾两家各藏半块黑玉，合璧方能开启先帝密诏所在；如今两半皆已失窃。",
        acquired_at_node="root",
        is_key=True,
    )
    clue_letter = StoryClueItem(
        clue_id="clue_ferry_letter",
        name="子时南渡口密信",
        category="暗号",
        summary="‘今夜子时，去南渡口。带铜扣来。若迟一步，苏晚必死。’顾行舟另嘱：先看火光颜色。",
        acquired_at_node="root",
        is_key=True,
    )
    clue_roster = StoryClueItem(
        clue_id="clue_guard_shift",
        name="城守司换防暗单",
        category="隐秘",
        summary="旧货栈密会中苏晚交出的半页残纸，显示城南夜巡已提前半个时辰撤岗。",
        acquired_at_node="node_ch3_warehouse",
        is_key=False,
    )
    clue_green_fire = StoryClueItem(
        clue_id="clue_green_fire_code",
        name="青火真暗号与暗云纹",
        category="暗号",
        summary="荒茶寮偷听所得铁证：南渡口‘只认青火，见红灯便动手’；且接走账册之人袖口绣着顾家船行管事暗云纹。",
        acquired_at_node="node_ch3_tail",
        is_key=True,
    )
    clue_army_seal = StoryClueItem(
        clue_id="clue_army_seal",
        name="黑旗军印残纹",
        category="物证",
        summary="当街亮扣逼出捕头破绽，确认其刀鞘黑线系法出自北境夜袭旧部，城守司内早有内应。",
        acquired_at_node="node_ch3_gate",
        is_key=True,
    )

    # Relationships presets
    rel_root = [
        StoryRelationshipState(character_name="苏晚", role_tag="顾家客卿", trust=1, tension=5, mood="暗中相助", note="义庄反手劈飞袖箭，立场未明但救过你一命"),
        StoryRelationshipState(character_name="顾行舟", role_tag="青石城旧友", trust=0, tension=6, mood="虚实难辨", note="交出密信却隐瞒顾家黑玉失踪细节"),
        StoryRelationshipState(character_name="青石城局势", role_tag="全城警戒", trust=0, tension=6, mood="山雨欲来", note="黑线捕头踹门查封，第三股势力已露锋芒"),
    ]

    # Chapter 3 texts
    tail_branch_text = """第三章 黑线捕头

铺门外的雨气混着铁甲锈味扑进堂屋。沈照没动柜台后的细刃，只将账房抽屉拉开半寸，抽出那本前年记旧货折损的蓝皮薄册，往柜面上一推。

“城守司要查封，沈某不敢拦。”他抬眼看着为首的捕头，语气平得像谈一笔寻常盐茶生意，“只是昨夜义庄的尸身若真牵扯北境旧案，这本老账带回衙门，怕得由城守大人亲自画押才好交差。”

那捕头目光在账册上顿了一息，又扫过一旁垂袖静立的顾行舟。刀鞘上那缕极细的黑线垂在虎口边，随着他拇指摩挲刀格微微晃动。

“顾公子倒清闲，一大早来沈家铺子品茶？”捕头皮笑肉不笑。

顾行舟轻掸袖口并不存在的灰：“城里商路要紧，沈东家的货若封了，顾家船行也得跟着误工。官爷拿了账册便请回吧，省得街坊看热闹，传出些不好听的风声。”

捕头哼了一声，抬手示意两名衙役抄走账册，临出门前却回头深深看了沈照一眼：“少东家脚底干净些。今晚城南风大，别乱跑。”

马蹄声才拐过街口，沈照便吹灭柜台上的残灯，抓起油布短氅绕进后院柴门。顾行舟在身后低唤了一声：“你真要一个人跟上去？”

“铺子留给你盯着。”沈照头也不回，脚步已踩进湿滑的后巷青石板，“那根黑线不是官衙的系法——是军中绑夜袭箭囊的死结。他们若不是城守司的人，这本账册绝不会进衙门证物房。”

雨丝又细细飘了下来。沈照沿着排水沟的屋檐影一路斜插过三条冷巷，果然在城隍庙后的荒茶寮外，看见那名捕头甩开了两名随行衙役，独自拐进一扇半塌的木门。

茶寮里没有点灯，只有炭盆里余着几点暗红火星。门缝里飘出一句极低的话，声音沙哑得像砂纸擦过铁片：

“顾家的人盯紧了。子时南渡口，只认青火，见红灯便动手——黑玉合不拢，就把姓沈的和姓苏的一并沉江。”

沈照指节一紧，掌心铜扣硌进肉里。

原来顾行舟没骗他。可炭盆边那只伸出来接账册的手，袖口绣的，偏偏是顾家船行管事才用的暗云纹。"""

    gate_branch_text = """第三章 当街亮扣

铺门被踹开的那一记闷响，惊飞了屋檐下躲雨的三只灰雀。

沈照没有退到柜台后，反而迎着潮冷的晨风往前迈了半步。他指间夹起那枚尚带着掌心温度的铜扣，不偏不倚，正好举在门外长街斜射进来的天光里。

“官爷查账之前，沈某先请教一件事。”沈照声音不高，却清清楚楚传进了门外探头看热闹的街坊耳里，“昨夜城守司在义庄拒收的尸身，身上掉了这枚铜扣。官爷刀鞘上这缕黑线，怎么和铜扣背面的军印刮痕是一路货色？”

捕头按在刀柄上的五指骤然收紧。他身后的两名衙役面面相觑，显然没听懂这话，可捕头眼底掠过的那一丝杀机，却没能逃过沈照的眼睛。

“一派胡言！”捕头冷喝一声，反手按住刀格，“沈照，你勾结北境逆党，还敢当街攀咬官差，拿下！”

“慢着。”

顾行舟缓步走到门边，月白袖口一抬，将一枚刻着青石城商行总印的玉牌亮了出来，语气温雅却寸步不让：“城守大人昨日才在府上饮过顾某的茶，并未提起今晨要拿人。捕头若真奉了密令，不妨请城守司签押的火票出来，叫整条南街的掌柜们都开开眼。”

雨雾里，街对面茶楼二层的木窗轻轻合上了一半。捕头余光扫过那扇窗，喉结微动，终究没敢当街拔刀。

他盯着沈照指间的铜扣，压低嗓子，声音冷得像淬了冰：“少东家好胆色。只是这青石城的天黑得早，光靠嘴皮子，护不住你想护的人。”

话音未落，捕头挥手带人撤出铺门，马蹄溅起一街泥水。

堂屋骤然安静下来。顾行舟收回玉牌，脸色比方才白了三分：“你把暗案捅到了街面上，第三股势力今晚绝不会按原定规矩交人。”

沈照合拢五指，将铜扣攥进掌心：“他们本来就没打算守规矩。刚才对面茶楼合窗的人，袖口露了一截暗青锦——城守司和顾家船行里，至少有一处已经烂透了。”"""

    # Chapter 4 Endings
    ch4_true_end_text = """第四章 青火破晓

子时将至，南渡口的大雾浓得伸手不见五指，江水拍打木桩的声响沉闷得像远处擂鼓。

沈照没有走官道，而是借着荒茶寮偷听来的底细，早在亥时三刻便绕到上游芦苇荡。他从怀里摸出一小包潮湿的硫磺铜末，洒在偷换来的旧渡船防风灯芯上——那簇原本该烧成赤红诱饵的火苗，在雾里幽幽转作了冷冽的青绿。

果然，不到半柱香，下游主栈道骤然亮起一盏赤红灯笼。

芦苇丛里立刻传来极轻的弓弦拉满声。

“动了！”暗处有人低喝。可紧接着，上游沈照这盏青火顺着江流漂了出来，船头空无一人，只挂着那枚顾字铜扣在风里轻晃。

主栈道阴影里，一名身披暗云纹斗篷的壮汉脸色剧变——正是顾家船行执掌水运的大管事周厉。他刚冲出半步想截住青火船，身后却骤然寒光一闪。

“周管事，船行的暗云纹，什么时候归黑旗营余孽调遣了？”

顾行舟的声音从雾里切了出来。紧接着，沈照自船棚阴影里翻身而下，灯柄细刃挑断绑住苏晚的麻绳，顺手将她护在身后。苏晚手腕虽有勒痕，反手夺过一名黑衣人腰间短刃，刀光如冷雨倾泻，瞬间封死了栈道退路。

周厉见大势已去，怒极反笑，自怀里甩出两块残缺黑玉碎片：“顾行舟！你顾家当年替先帝藏密诏，如今却想独吞功劳——”

话未说完，沈照弹指一记铜钱打偏他手腕，两半黑玉在空中相撞，发出一声极清越的玉鸣，严丝合缝地落进沈照铺开的短氅里。

雾气散开时，天边已泛起一线微凉的鱼肚白。城守司真正被顾行舟连夜惊动的亲兵举着火把封住了渡口，周厉与那名黑线捕头一并束手就擒。

苏晚站在潮湿的木栈道边，望着江面渐散的青烟，神色头一次松动下来：“两半黑玉合璧，密诏的下落，你打算交给谁？”

沈照将已熄灭的旧风灯轻轻放在栏杆上，目光越过微亮的江雾，看向身后同样沉默的顾行舟。

“祖父说过，黑玉离手，别信笑脸。”他收起严丝合缝的黑玉，声音平淡却再无迷惘，“但今夜之后，青石城的账，该由活下来的人一笔笔算清楚。”"""

    ch4_good_end_text = """第四章 江雾双刃

子时江雾锁住了整条南渡口。沈照与苏晚依着旧货栈里商议的退路，没有从正面灯火处露面，而是踩着半浸在江水里的旧木排，悄无声息摸到了栈道底侧。

远岸同时燃起了青绿与赤红两簇火把。

“顾行舟说过，别信口令，先看火光。”苏晚低声贴近木柱，目光如鹰，“赤红那簇周围脚步杂乱，像是诱兵；青绿火把下只停着一艘乌篷船，但吃水极深。”

沈照没有赌哪一盏是真。他摸出火折子，点燃一捆浸了桐油的芦苇，顺着江风甩向赤红火把旁的货垛。火势借风骤起，岸上埋伏的十余名黑衣人顿时阵脚大乱。

趁着火光映红半边江雾，沈照与苏晚一左一右跃上青火乌篷船。船舱里并无顾家黑玉，只有一名蒙面头目正准备将半箱账册沉江。

刀刃交击三合，蒙面人见讨不到便宜，竟反手击穿船底木板，借着浑浊江水遁入暗流。沈照拼着左肩挨了一记掌风，硬是从半沉的舱室里捞出那只浸湿的铁盒——里面赫然躺着沈家失窃的那半块黑玉，以及一封盖着顾家船行印记的调货单。

岸上马蹄声由远及近，顾行舟带着家丁赶到渡口，看着浑身湿透的沈照与苏晚，眼底掠过一丝极难察觉的复杂。

“人救回来了？”他问。

“救回来了。”沈照按住隐隐作痛的肩头，不动声色将那张船行调货单扣在掌心深处，“只是放跑了正主。顾行舟，这出戏，还没唱完。”

江风卷着未散的硝烟吹过青石城南。黑玉寻回了一半，人也活着走出了南渡口——可顾家深宅里的那只黑手，依旧藏在雾后。"""

    ch4_normal_end_text = """第四章 灰烬残玉

沈照把铜扣递给顾行舟的时候，铺子里那盏灯刚好爆了一朵灯花。

“你去正岸赴约，我绕上游废窑。”沈照盯着这位相识十年的旧友，“若你真是局外人，今晚过后，沈某向你赔罪。”

子时的南渡口没有如期起雾，反而刮起一阵刺骨江风。沈照伏在废窑断墙后，清楚看见顾行舟独自提灯走上栈道，与那名刀鞘缠黑线的捕头低声交谈了整整十息——没有拔刀，没有争执，顾行舟甚至亲手递过去一只锦囊。

沈照心口像压了一块冷铁。

他不等对方察觉，纵身跃下窑坡，细刃横在顾行舟颈侧，冷声问：“苏晚在哪？”

顾行舟没有躲，月白长衫在江风里猎猎作响，苦笑得比哭还难看：“我若不交出假黑玉稳住他们，苏晚三刻前就已经沉了江。沈照，你终究还是不信我。”

话音未落，林间箭矢破空。混战中苏晚从下游货船挣脱赶来，替沈照挡开一刀，却也眼睁睁看着黑线捕头趁乱烧毁了栈道木亭，卷着真假难辨的线索消失在夜色里。

大火烧塌了半座旧渡亭，火星落进江水里滋滋作响。

沈照站在灰烬边，手里只剩祖父留下的半块冷玉和满心裂痕。顾行舟没再辩解，转身没入青石城的黑夜，自那之后，两家再未往来。

天亮前，沈照背起行囊离开青石城，一路向北。他知道，真正的黑旗营旧案，远在千里之外的风雪里等着他独自去查。"""

    ch4_bad_end_text = """第四章 红灯沉江

子时江雾太厚，厚得连风灯的光都照不出三步远。

听见栈道尽头传来疑似苏晚的闷哼声，沈照心神微乱，终究没有等第二簇火光亮起，便循着那盏孤零零的赤红灯笼冲上了木栈道。

脚刚踩实第三块木板，身后便传来铁链绷紧的绞盘声。

红灯骤灭。四面八方同时亮起十二支火把，将整段窄窄的木栈道围得水泄不通。刀鞘缠黑线的捕头缓步从雾里走出，手里拎着一条沾水的墨青发带——却根本不见苏晚的人影。

“少东家重情义，果然好猜。”捕头轻笑一声，挥手示意弩手上弦，“顾公子怕你死得不明白，特意让在下带句话：黑玉在谁手里不重要，只要姓沈的不再查下去，青石城便能太平。”

沈照背靠冰冷江雾，灯柄细刃在火光里泛起最后一抹寒芒。他明白自己踩中了最致命的诱饵——没有摸清青火暗号，也没有拆穿城中内鬼，便孤身闯进了死局。

箭雨破雾而来，风灯坠入漆黑江面，火光挣扎了一瞬，便被涌上来的潮水彻底吞没。

青石城的夜雨重新落了下来，像是从未发生过任何事。"""

    # Build nodes
    root_node = StoryBranchNode(
        node_id="root",
        parent_id=None,
        chapter_number=2,
        title="雨夜义庄 · 捕头踹门",
        chapter_subtitle="青石城第 1–2 章 · 原著起点",
        branch_label="原著正史",
        text=source_text.strip(),
        summary="青石城夜雨中，沈家半块黑玉失窃。沈照在义庄查出‘顾’字铜扣并遇苏晚暗助；次日顾行舟揭示密诏与南渡口之约，刀鞘缠黑线的捕头随即踹开铺门。",
        ambience_preset="rain_night",
        status="root",
        source_run_id=source_run_id,
        relationships=rel_root,
        clues=[clue_button, clue_jade, clue_letter],
        consequence_notices=[
            "❖ 载入原著档案：已收录 3 项关键初始线索",
            "❖ 危机触发：黑线捕头已踹开沈家铺门",
        ],
        media=_media("/static/theater/scene-yizhuan.jpg"),
        choices=[
            StoryChoiceOption(
                id="branch_warehouse",
                title="旧货栈暗会 · 先保苏晚并审顾行舟",
                tone_tag="稳健追查",
                hook_excerpt="雨停之后，城西旧货栈后院门虚掩着。沈照推门而入，把铜扣、假账和黑玉的疑点摆上桌面。",
                character_focus=["沈照", "苏晚", "顾行舟"],
                emotional_direction="克制压迫，三方各怀顾忌，在旧账与真假承诺间互探底牌。",
                must_happen=["在旧货栈会合苏晚与顾行舟", "追问顾家半块黑玉的失踪真相"],
                consequences=["顾行舟信任 +1", "获取线索：城守司换防暗单"],
                stat_effects=["顾行舟 · 信任 +1", "新线索：城守司换防暗单"],
                preview_image_url="/static/theater/scene-warehouse.jpg",
                child_node_ids=["node_ch3_warehouse"],
            ),
            StoryChoiceOption(
                id="branch_tail_captain",
                title="反盯黑线捕头 · 顺藤摸出第三股势力",
                tone_tag="暗流试探",
                hook_excerpt="交出半本旧账脱身，转头借雨巷暗道尾随刀鞘缠黑线的捕头，直到荒茶寮炭盆微光处。",
                character_focus=["沈照", "顾行舟"],
                emotional_direction="孤身涉险的冷峻追踪，揭开‘只认青火’与暗云纹内鬼铁证。",
                must_happen=["借旧账脱身盯梢捕头", "偷听荒茶寮暗号与船行内鬼"],
                consequences=["解锁核心铁证：青火暗号", "可开启隐藏真结局线"],
                stat_effects=["解锁关键线索：青火真暗号与暗云纹", "真结局路线已开启"],
                preview_image_url="/static/theater/scene-tail.jpg",
                child_node_ids=["node_ch3_tail"],
            ),
            StoryChoiceOption(
                id="branch_confront_gate",
                title="当街亮扣 · 逼城守司与顾家摊牌",
                tone_tag="破局险招",
                hook_excerpt="铺门踹开的刹那不退反进，当着满街眼线亮出顾字铜扣，逼捕头在青天白日下露怯。",
                character_focus=["沈照", "顾行舟"],
                emotional_direction="锋芒毕露的险招，把暗案当街炸到明面。",
                must_happen=["当街亮扣试探黑线捕头", "迫使顾行舟出手保局"],
                consequences=["全城警戒 +2", "获取线索：黑旗军印残纹"],
                stat_effects=["全城警戒度飙升", "新线索：黑旗军印残纹"],
                preview_image_url="/static/theater/scene-gate-confront.jpg",
                child_node_ids=["node_ch3_gate"],
            ),
        ],
    )

    node_warehouse = StoryBranchNode(
        node_id="node_ch3_warehouse",
        parent_id="root",
        chapter_number=3,
        title="旧货栈暗会",
        chapter_subtitle="第三章 · 稳健追查线",
        branch_label="稳健追查",
        choice_id="branch_warehouse",
        choice_title="旧货栈暗会 · 先保苏晚并审顾行舟",
        variant_index=1,
        text=showcase_excerpt.strip(),
        summary="雨停后三人在城西旧货栈秘会，围绕铜扣、城守司换防与南渡口暗号展开拉锯，为子时赴约埋下生死博弈。",
        ambience_preset="rain_night",
        status="completed",
        trust_status="pass",
        quality_summary=evaluation_summary,
        blind_summary="原创示范分岔 · 节奏克制、人物声口稳定",
        source_run_id=source_run_id,
        relationships=[
            StoryRelationshipState(character_name="苏晚", role_tag="顾家客卿", trust=2, tension=5, mood="审慎同盟", note="交出城守司换防暗单，愿与你水路同行"),
            StoryRelationshipState(character_name="顾行舟", role_tag="青石城旧友", trust=1, tension=5, mood="暂时结盟", note="察觉你克制未掀桌，透出火光提醒"),
            StoryRelationshipState(character_name="青石城局势", role_tag="全城警戒", trust=0, tension=6, mood="暗流涌动", note="城南夜巡已提前撤岗"),
        ],
        clues=[clue_button, clue_jade, clue_letter, clue_roster],
        consequence_notices=[
            "❖ 顾行舟记住了你的克制 · 信任 +1",
            "❖ 苏晚交出物证：城守司换防暗单",
        ],
        media=_media("/static/theater/scene-warehouse.jpg"),
        beats=[
            StoryVisualBeat(
                beat_id="beat_wh_1",
                label="第一幕 · 雨后旧货栈推门",
                start_paragraph=0,
                end_paragraph=4,
                focus_characters=["沈照", "苏晚", "顾行舟"],
                camera_note="中远景缓慢推镜：冷月照湿石板，虚掩木门透出豆大灯火",
                audio_note="雨停屋檐滴水声、木门轻吱呀声",
                media=_media("/static/theater/scene-warehouse.jpg"),
            ),
            StoryVisualBeat(
                beat_id="beat_wh_2",
                label="第二幕 · 铜扣对峙与渡口伏笔",
                start_paragraph=5,
                end_paragraph=99,
                focus_characters=["沈照", "顾行舟", "苏晚"],
                camera_note="低机位特写：火光摇曳，镜头转向雾锁南渡口意象",
                audio_note="低沉弦乐铺底、远处江雾风声",
                media=_media("/static/theater/scene-ferry.jpg"),
            ),
        ],
        choices=[
            StoryChoiceOption(
                id="ch4_wh_ally",
                title="水路潜袭 · 与苏晚放火破渡口埋伏",
                tone_tag="稳健追查",
                hook_excerpt="不赌青红双火真假，踩着江边木排潜近乌篷船，一把桐油火打乱岸上埋伏。",
                character_focus=["沈照", "苏晚"],
                consequences=["保住苏晚并夺回半块黑玉", "触发结局：江雾孤舟"],
                stat_effects=["苏晚 · 信任 +2", "进入 GOOD END 路线"],
                preview_image_url="/static/theater/scene-ferry.jpg",
                child_node_ids=["node_ch4_warehouse_ally"],
            ),
            StoryChoiceOption(
                id="ch4_wh_bait_gu",
                title="废窑设伏 · 试探顾行舟究竟忠奸",
                tone_tag="暗流试探",
                hook_excerpt="把铜扣交给顾行舟让他走正岸，自己伏在废窑暗处——亲眼看看他究竟和谁接头。",
                character_focus=["沈照", "顾行舟"],
                consequences=["顾行舟信任剧降", "触发结局：灰烬残玉"],
                stat_effects=["顾行舟 · 信任 -3", "进入 NORMAL END 路线"],
                preview_image_url="/static/theater/scene-tail.jpg",
                child_node_ids=["node_ch4_gu_betrayal"],
            ),
            StoryChoiceOption(
                id="ch4_wh_rush_red",
                title="孤身闯红灯 · 听见异响立刻强冲栈道",
                tone_tag="破局险招",
                hook_excerpt="江雾深处传来疑似苏晚的闷哼，不等第二簇火光亮起，沈照提刃直冲红灯栈道。",
                character_focus=["沈照"],
                consequences=["极高致命风险", "缺乏暗号可能踏入死局"],
                stat_effects=["危机值飙升至满格", "进入高危分支"],
                preview_image_url="/static/theater/scene-yizhuan.jpg",
                child_node_ids=["node_ch4_tragic_trap"],
            ),
        ],
    )

    node_tail = StoryBranchNode(
        node_id="node_ch3_tail",
        parent_id="root",
        chapter_number=3,
        title="黑线捕头",
        chapter_subtitle="第三章 · 暗流试探线",
        branch_label="暗流试探 · 平行线",
        choice_id="branch_tail_captain",
        choice_title="反盯黑线捕头 · 顺藤摸出第三股势力",
        variant_index=1,
        text=tail_branch_text.strip(),
        summary="沈照交出旧账脱身并暗中尾随黑线捕头至荒茶寮，偷听到‘只认青火’暗号，却惊见接头人袖口绣着顾家船行暗云纹。",
        ambience_preset="teahouse_ember",
        status="completed",
        trust_status="pass",
        quality_summary="平行世界线示范：保留原著冷峻短句与悬念钩子，解锁真结局核心线索。",
        blind_summary="平行分支示范 · 含关键线索「青火暗号与暗云纹」",
        source_run_id=source_run_id,
        relationships=[
            StoryRelationshipState(character_name="苏晚", role_tag="顾家客卿", trust=1, tension=7, mood="身陷险境", note="敌方计划子时将其沉江，急需营救"),
            StoryRelationshipState(character_name="顾行舟", role_tag="青石城旧友", trust=1, tension=6, mood="疑似遭背叛", note="已证实船行大管事勾结黑线势力"),
            StoryRelationshipState(character_name="青石城局势", role_tag="全城警戒", trust=0, tension=7, mood="真相浮现", note="你已抢先掌握青火暗号与内鬼铁证"),
        ],
        clues=[clue_button, clue_jade, clue_letter, clue_green_fire],
        consequence_notices=[
            "❖ 关键线索解锁：青火真暗号与暗云纹",
            "❖ 已满足隐藏真结局「青火破晓」开启条件！",
        ],
        media=_media("/static/theater/scene-tail.jpg"),
        beats=[
            StoryVisualBeat(
                beat_id="beat_tail_1",
                label="第一幕 · 铺门交账脱身",
                start_paragraph=0,
                end_paragraph=6,
                focus_characters=["沈照", "顾行舟"],
                camera_note="室内侧逆光，铜扣与账册在柜面反光",
                audio_note="马蹄雨声渐远，铁甲摩擦轻响",
                media=_media("/static/theater/scene-gate-confront.jpg"),
            ),
            StoryVisualBeat(
                beat_id="beat_tail_2",
                label="第二幕 · 荒茶寮偷听青火暗号",
                start_paragraph=7,
                end_paragraph=99,
                focus_characters=["沈照"],
                camera_note="窄巷屋檐前景窥视构图，半塌木门内炭盆火星微明",
                audio_note="细雨敲瓦、沙哑低语、炭火噼啪",
                media=_media("/static/theater/scene-tail.jpg"),
            ),
        ],
        choices=[
            StoryChoiceOption(
                id="ch4_true_green_fire",
                title="✦ 偷换青火 · 反制船行内鬼并合璧黑玉",
                tone_tag="隐藏真结局",
                hook_excerpt="凭荒茶寮听来的‘只认青火’与暗云纹铁证，提早半个时辰联手顾行舟布网，以假青火钓出周厉！",
                character_focus=["沈照", "苏晚", "顾行舟"],
                consequences=["救出苏晚", "两半黑玉合璧", "解锁 TRUE END · 青石破晓"],
                required_clue_ids=["clue_green_fire_code"],
                stat_effects=["全员信任拉满", "解锁 TRUE END"],
                is_secret=True,
                preview_image_url="/static/theater/scene-true-dawn.jpg",
                child_node_ids=["node_ch4_true_end"],
            ),
            StoryChoiceOption(
                id="ch4_tail_bait_gu",
                title="怀疑顾行舟 · 废窑独自盯防旧友",
                tone_tag="暗流试探",
                hook_excerpt="看见暗云纹后彻底疑心顾行舟，决定不向他透底，孤身伏在废窑看他如何收场。",
                character_focus=["沈照", "顾行舟"],
                consequences=["错失联手良机", "触发结局：灰烬残玉"],
                stat_effects=["顾行舟 · 信任 -3", "进入 NORMAL END 路线"],
                preview_image_url="/static/theater/scene-ferry.jpg",
                child_node_ids=["node_ch4_gu_betrayal"],
            ),
            StoryChoiceOption(
                id="ch4_tail_rush_red",
                title="不等子时 · 循红灯强袭栈道劫人",
                tone_tag="破局险招",
                hook_excerpt="担心苏晚挺不到子时，沈照不顾暗号孤身突入红灯区域。",
                character_focus=["沈照"],
                consequences=["落入弩手合围陷阱", "触发结局：红灯沉江"],
                stat_effects=["致命伏击风险", "进入 BAD END 路线"],
                preview_image_url="/static/theater/scene-yizhuan.jpg",
                child_node_ids=["node_ch4_tragic_trap"],
            ),
        ],
    )

    node_gate = StoryBranchNode(
        node_id="node_ch3_gate",
        parent_id="root",
        chapter_number=3,
        title="当街亮扣",
        chapter_subtitle="第三章 · 破局险招线",
        branch_label="破局险招 · 平行线",
        choice_id="branch_confront_gate",
        choice_title="当街亮扣 · 逼城守司与顾家摊牌",
        variant_index=1,
        text=gate_branch_text.strip(),
        summary="沈照当街亮出铜扣戳破黑线捕头来历，顾行舟亮商行玉牌压住场面；对面茶楼悄然合窗，城中暗线被迫提前暴露。",
        ambience_preset="dawn_tension",
        status="completed",
        trust_status="pass",
        quality_summary="高张力正面交锋分支，人物台词锋利克制，全城警戒度飙升。",
        blind_summary="平行分支示范 · 正面掀桌路线",
        source_run_id=source_run_id,
        relationships=[
            StoryRelationshipState(character_name="苏晚", role_tag="顾家客卿", trust=1, tension=8, mood="处境危急", note="暗案捅到明面，敌人可能提前动手"),
            StoryRelationshipState(character_name="顾行舟", role_tag="青石城旧友", trust=1, tension=7, mood="被迫入局", note="当街亮玉牌护你，但也对你打乱节奏心存戒备"),
            StoryRelationshipState(character_name="青石城局势", role_tag="全城警戒", trust=0, tension=9, mood="剑拔弩张", note="茶楼暗青锦眼线已惊动幕后人"),
        ],
        clues=[clue_button, clue_jade, clue_letter, clue_army_seal],
        consequence_notices=[
            "❖ 顾行舟当街亮玉牌保局 · 局势警戒 +3",
            "❖ 新线索收录：黑旗军印残纹",
        ],
        media=_media("/static/theater/scene-gate-confront.jpg"),
        beats=[
            StoryVisualBeat(
                beat_id="beat_gate_1",
                label="第一幕 · 铺门亮扣对峙",
                start_paragraph=0,
                end_paragraph=5,
                focus_characters=["沈照", "顾行舟"],
                camera_note="冷晨长街逆光对峙，特写指间暗铜扣与刀鞘黑线",
                audio_note="晨街湿冷风声、铁甲压迫低响",
                media=_media("/static/theater/scene-gate-confront.jpg"),
            ),
            StoryVisualBeat(
                beat_id="beat_gate_2",
                label="第二幕 · 茶楼合窗暗线现形",
                start_paragraph=6,
                end_paragraph=99,
                focus_characters=["沈照", "顾行舟"],
                camera_note="仰拍二楼木窗轻合，转入微暗堂屋沉默对话",
                audio_note="马蹄渐远、窗棂轻合声",
                media=_media("/static/theater/scene-warehouse.jpg"),
            ),
        ],
        choices=[
            StoryChoiceOption(
                id="ch4_gate_water_raid",
                title="借乱奇袭 · 趁夜色从水路抢攻渡口",
                tone_tag="稳健追查",
                hook_excerpt="敌方已被当街惊动，沈照反其道而行，与苏晚汇合后从水路纵火破局。",
                character_focus=["沈照", "苏晚"],
                consequences=["抢回半块黑玉", "触发结局：江雾孤舟"],
                preview_image_url="/static/theater/scene-ferry.jpg",
                child_node_ids=["node_ch4_warehouse_ally"],
            ),
            StoryChoiceOption(
                id="ch4_gate_suspect_gu",
                title="逼问顾行舟 · 废窑摊牌彻底决裂",
                tone_tag="暗流试探",
                hook_excerpt="既然看见暗青锦与顾家纠缠不清，今晚便在废窑把十年的账一次算清。",
                character_focus=["沈照", "顾行舟"],
                consequences=["旧友反目", "触发结局：灰烬残玉"],
                preview_image_url="/static/theater/scene-tail.jpg",
                child_node_ids=["node_ch4_gu_betrayal"],
            ),
            StoryChoiceOption(
                id="ch4_gate_red_trap",
                title="硬闯红灯栈道 · 孤身强救苏晚",
                tone_tag="破局险招",
                hook_excerpt="不顾顾行舟阻拦，提刃直扑南渡口红灯亮起处。",
                character_focus=["沈照"],
                consequences=["孤军深入死局", "触发结局：红灯沉江"],
                preview_image_url="/static/theater/scene-yizhuan.jpg",
                child_node_ids=["node_ch4_tragic_trap"],
            ),
        ],
    )

    node_true_end = StoryBranchNode(
        node_id="node_ch4_true_end",
        parent_id="node_ch3_tail",
        chapter_number=4,
        title="青火破晓",
        chapter_subtitle="第四章 · TRUE ENDING · 顾命真相",
        branch_label="✦ 隐藏真结局",
        choice_id="ch4_true_green_fire",
        choice_title="偷换青火 · 反制船行内鬼并合璧黑玉",
        variant_index=1,
        text=ch4_true_end_text.strip(),
        summary="凭荒茶寮偷听来的青火暗号与暗云纹铁证，沈照联手顾行舟与苏晚设局擒获船行大管事周厉，两半黑玉终在破晓渡口合璧。",
        ambience_preset="dawn_tension",
        status="completed",
        trust_status="pass",
        quality_summary="真结局终章：回收前文黑玉、铜扣、火光颜色与船行暗线全部伏笔。",
        blind_summary="TRUE END · 全伏笔回收示范终章",
        source_run_id=source_run_id,
        relationships=[
            StoryRelationshipState(character_name="苏晚", role_tag="并肩同行", trust=5, tension=2, mood="生死之交", note="亲手斩断险局，彻底放下顾家束缚"),
            StoryRelationshipState(character_name="顾行舟", role_tag="重拾信任", trust=4, tension=2, mood="冰释前嫌", note="清除了船行内鬼，与你并立破晓江岸"),
            StoryRelationshipState(character_name="青石城局势", role_tag="破晓清算", trust=3, tension=2, mood="雨过天晴", note="第三股势力落网，密诏新篇开启"),
        ],
        clues=[clue_button, clue_jade, clue_letter, clue_green_fire],
        consequence_notices=[
            "❖ 达成隐藏真结局：TRUE END · 青石破晓",
            "❖ 关键物证「两半黑玉」已合璧！",
        ],
        ending=StoryEndingInfo(
            ending_code="TRUE END · 01",
            title="青石破晓 · 顾命合璧",
            tier="true",
            epilogue="雨停雾散，两半黑玉重归完整。你没有被笑脸迷惑，也没有在疑忌中孤立无援——青石城真正的故事，才刚刚翻开下一页。",
            unlock_summary="凭「青火真暗号与暗云纹」铁证智破死局，全员存活且回收全部核心伏笔。",
        ),
        media=_media("/static/theater/scene-true-dawn.jpg"),
        beats=[
            StoryVisualBeat(
                beat_id="beat_true_1",
                label="第一幕 · 子时青火诱敌",
                start_paragraph=0,
                end_paragraph=5,
                focus_characters=["沈照", "顾行舟"],
                camera_note="浓雾江面幽绿青火缓缓漂近，杀机四伏",
                audio_note="江水拍桩、弓弦轻绷声",
                media=_media("/static/theater/scene-ferry.jpg"),
            ),
            StoryVisualBeat(
                beat_id="beat_true_2",
                label="第二幕 · 破晓黑玉合璧",
                start_paragraph=6,
                end_paragraph=99,
                focus_characters=["沈照", "苏晚", "顾行舟"],
                camera_note="晨曦金光刺破江雾，前景木栏上两半黑玉严丝合缝",
                audio_note="雾散微风与温暖五声弦乐破晓和弦",
                media=_media("/static/theater/scene-true-dawn.jpg"),
            ),
        ],
        choices=[],
    )

    node_good_end = StoryBranchNode(
        node_id="node_ch4_warehouse_ally",
        parent_id="node_ch3_warehouse",
        chapter_number=4,
        title="江雾双刃",
        chapter_subtitle="第四章 · GOOD ENDING · 雾中生机",
        branch_label="★ 良好结局",
        choice_id="ch4_wh_ally",
        choice_title="水路潜袭 · 与苏晚放火破渡口埋伏",
        variant_index=1,
        text=ch4_good_end_text.strip(),
        summary="沈照与苏晚水路纵火破伏，负伤夺回沈家半块黑玉及船行调货单，成功活出南渡口，但幕后黑手仍隐在顾府深处。",
        ambience_preset="river_fog",
        status="completed",
        trust_status="pass",
        quality_summary="留有长篇续写余韵的良好结局，苏晚羁绊大幅提升。",
        blind_summary="GOOD END · 适合继续向第 5 章深入顾府暗线",
        source_run_id=source_run_id,
        relationships=[
            StoryRelationshipState(character_name="苏晚", role_tag="生死搭档", trust=4, tension=3, mood="高度信任", note="与你水路并肩杀出重围"),
            StoryRelationshipState(character_name="顾行舟", role_tag="扑朔迷离", trust=1, tension=6, mood="疑云未散", note="调货单指向顾家船行，真相尚待深挖"),
            StoryRelationshipState(character_name="青石城局势", role_tag="暗潮延续", trust=0, tension=6, mood="余波未平", note="半块黑玉归位，暗敌已遁入水雾"),
        ],
        clues=[clue_button, clue_jade, clue_letter, clue_roster],
        consequence_notices=[
            "❖ 达成结局：GOOD END · 江雾孤舟",
            "❖ 提示：尝试回溯到原稿走「黑线捕头」线可解锁隐藏真结局！",
        ],
        ending=StoryEndingInfo(
            ending_code="GOOD END · 02",
            title="江雾孤舟 · 半玉归位",
            tier="good",
            epilogue="你护住了苏晚，也夺回了沈家那半块黑玉。只是顾家船行的印记仍像一根刺扎在掌心——若想彻底揪出内鬼，或许该回到捕头踹门那一刻换条路走。",
            unlock_summary="水路破局全员生还，保留后续长篇悬念。",
        ),
        media=_media("/static/theater/scene-ferry.jpg"),
        choices=[],
    )

    node_normal_end = StoryBranchNode(
        node_id="node_ch4_gu_betrayal",
        parent_id="node_ch3_warehouse",
        chapter_number=4,
        title="灰烬残玉",
        chapter_subtitle="第四章 · NORMAL ENDING · 旧友反目",
        branch_label="◆ 宿命结局",
        choice_id="ch4_wh_bait_gu",
        choice_title="废窑设伏 · 试探顾行舟究竟忠奸",
        variant_index=1,
        text=ch4_normal_end_text.strip(),
        summary="废窑中沈照利刃加颈质问顾行舟，误会与猜忌令十年旧友彻底决裂，栈道焚毁后沈照携半玉孤身北上。",
        ambience_preset="teahouse_ember",
        status="completed",
        trust_status="pass",
        quality_summary="情绪克制而凌厉的悲凉分道线，张力十足。",
        blind_summary="NORMAL END · 旧友决裂分岔",
        source_run_id=source_run_id,
        relationships=[
            StoryRelationshipState(character_name="苏晚", role_tag="擦肩而过", trust=2, tension=5, mood="黯然神伤", note="替你挡下一刀却无力挽回你与顾行舟的裂痕"),
            StoryRelationshipState(character_name="顾行舟", role_tag="旧友决裂", trust=-4, tension=9, mood="彻底心寒", note="转身没入黑夜，十年情谊化为灰烬"),
            StoryRelationshipState(character_name="青石城局势", role_tag="残局远走", trust=-1, tension=7, mood="孤身北上", note="线索焚毁，独行千里追查北境旧案"),
        ],
        clues=[clue_button, clue_jade, clue_letter, clue_roster],
        consequence_notices=[
            "❖ 顾行舟对你彻底失望 · 信任降至 -4",
            "❖ 达成结局：NORMAL END · 灰烬残玉",
        ],
        ending=StoryEndingInfo(
            ending_code="NORMAL END · 03",
            title="灰烬残玉 · 分道扬镳",
            tier="normal",
            epilogue="祖父说别信城里任何一个笑脸，你照做了——代价是亲手斩断了最后一段旧情。北上的风雪很冷，而真相还在千里之外。",
            unlock_summary="疑心战胜信任，开启孤独北上支线。",
        ),
        media=_media("/static/theater/scene-tail.jpg"),
        choices=[],
    )

    node_bad_end = StoryBranchNode(
        node_id="node_ch4_tragic_trap",
        parent_id="node_ch3_warehouse",
        chapter_number=4,
        title="红灯沉江",
        chapter_subtitle="第四章 · BAD ENDING · 雨夜无声",
        branch_label="✕ 悲剧结局",
        choice_id="ch4_wh_rush_red",
        choice_title="孤身闯红灯 · 听见异响立刻强冲栈道",
        variant_index=1,
        text=ch4_bad_end_text.strip(),
        summary="沈照未辨清青红火光真伪便冲入赤红灯笼陷阱，遭十二名黑衣弩手合围，旧风灯坠入漆黑江面。",
        ambience_preset="rain_night",
        status="completed",
        trust_status="pass",
        quality_summary="高悬疑代价演示线：展示盲目决策的真实后果，鼓励 S/L 回溯探索。",
        blind_summary="BAD END · 建议点击回溯重选分岔",
        source_run_id=source_run_id,
        relationships=[
            StoryRelationshipState(character_name="苏晚", role_tag="音讯断绝", trust=1, tension=10, mood="下落不明", note="红灯处只余一条湿透的墨青发带"),
            StoryRelationshipState(character_name="顾行舟", role_tag="局中迷影", trust=-2, tension=10, mood="真假莫辨", note="捕头临刑前留下的话真假难辨"),
            StoryRelationshipState(character_name="青石城局势", role_tag="暗夜封城", trust=-5, tension=10, mood="死局已成", note="旧风灯沉江，青石城夜雨无声"),
        ],
        clues=[clue_button, clue_jade, clue_letter],
        consequence_notices=[
            "❖ 踏入赤红假火陷阱 · 陷入死局",
            "❖ 达成结局：BAD END · 红灯沉江（可随时 S/L 回溯改命）",
        ],
        ending=StoryEndingInfo(
            ending_code="BAD END · 04",
            title="红灯沉江 · 孤灯熄灭",
            tier="bad",
            epilogue="江雾里那一盏赤红灯笼，本就是为你重情义的弱点准备的。命运尚未定格——回到上一处岔路口，去查清真正该信的那簇火光。",
            unlock_summary="未掌握暗号即强闯红灯陷阱，触发悲剧结局。",
        ),
        media=_media("/static/theater/scene-yizhuan.jpg"),
        choices=[],
    )

    return StoryTree(
        tree_id=tree_id,
        work_title=work_title,
        source_filename=source_filename,
        root_node_id="root",
        active_node_id="node_ch3_warehouse",
        visual_bible=visual_bible,
        nodes={
            "root": root_node,
            "node_ch3_warehouse": node_warehouse,
            "node_ch3_tail": node_tail,
            "node_ch3_gate": node_gate,
            "node_ch4_true_end": node_true_end,
            "node_ch4_warehouse_ally": node_good_end,
            "node_ch4_gu_betrayal": node_normal_end,
            "node_ch4_tragic_trap": node_bad_end,
        },
    )
