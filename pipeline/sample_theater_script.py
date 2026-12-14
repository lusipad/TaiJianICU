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

    # Shared Clues (9 clues across Chapters 1-6)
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
        summary="旧货栈密会中苏晚交出的半页残纸，显示城南夜巡已提前半个时辰撤岗，明显有人替船坞放行。",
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
    clue_grain_ledger = StoryClueItem(
        clue_id="clue_grain_ledger",
        name="北境军粮密账",
        category="物证",
        summary="顾府水榭暗库所得夹层账簿，记录大管事周厉三年来暗中转运私铁与军粮，实为当年构陷黑旗营的赃证。",
        acquired_at_node="node_ch4_gu_mansion",
        is_key=True,
    )
    clue_magistrate_seal = StoryClueItem(
        clue_id="clue_magistrate_seal",
        name="城守私印残片与盐仓令",
        category="物证",
        summary="醉墨楼交手截获的暗青锦信物，印纹直指城守司幕僚与城南旧盐仓密押点。",
        acquired_at_node="node_ch4_teahouse_duel",
        is_key=True,
    )
    clue_black_banner_roll = StoryClueItem(
        clue_id="clue_black_banner_roll",
        name="黑旗营旧名录与先帝密诏",
        category="隐秘",
        summary="记录十年前北境三百冤魂姓名与真凶画押的血册，配以合璧黑玉所启密诏，足以倾覆幕后黑手。",
        acquired_at_node="node_ch5_imperial_vault",
        is_key=True,
    )

    rel_root = [
        StoryRelationshipState(character_name="苏晚", role_tag="顾家客卿", trust=1, tension=5, mood="暗中相助", note="义庄反手劈飞袖箭，立场未明但救过你一命"),
        StoryRelationshipState(character_name="顾行舟", role_tag="青石城旧友", trust=0, tension=6, mood="虚实难辨", note="交出密信却隐瞒顾家黑玉失踪细节"),
        StoryRelationshipState(character_name="青石城局势", role_tag="全城警戒", trust=0, tension=6, mood="山雨欲来", note="黑线捕头踹门查封，第三股势力已露锋芒"),
    ]

    # =========================================================================
    # Chapter 3 Texts (Expanded full literary chapters)
    # =========================================================================
    warehouse_extra = """
炭盆里的余火跳了一下，把顾行舟半边脸照得忽明忽暗。苏晚没有坐，只背靠着发潮的杉木柱，手指一直搭在短刃柄上，眼睛却落在桌心那枚泛着冷光的铜扣上。

“城南夜巡换防的时辰，今夜提前了半个时辰。”苏晚忽地开口，从袖口抖出半页被雨水洇皱的薄纸，推到灯影之下，“这是我戌时初从船行外院账房顺出来的。城守司要封你的铺子，不是为了查账，是为了拖住你和顾公子，好让南渡口清场。”

顾行舟接过那半页换防暗单，指腹在纸角一处极小的墨印上摩挲了一瞬，眉峰陡然压低：“这是船行大管事周厉常用的私记。难怪这半个月来，父亲闭门养病，外院水运账目却总有几笔对不上。”

沈照没有立刻接话，反而抬眼盯着顾行舟：“顾行舟，你顾家水运船行管着青石城一半码头。周厉真能瞒着你把人手调到义庄、又买通城守司换防？”

屋里静了足有三息。檐角残留的雨水顺着破瓦滴下来，砸在门外青石板上，一声一声，清脆得让人心里发紧。

顾行舟将残纸慢慢折好，抬起头时，那副惯常的温雅皮相彻底收了起来，眼底只剩疲惫与冷意：“三年前北境旧案重提，顾家老宅里便不止我一个主事。周厉背后站着城守司的钱幕僚，甚至可能连着京里当年经手黑旗营案子的人。我今日若敢直接动周厉，明早顾家满门便会被扣上私藏逆党遗物的罪名。”

“所以你不敢明查，只能借我的手把水搅浑。”沈照声音平静，却一针见血。

“是。”顾行舟倒没有躲闪，直言承认，“可我没骗你。苏晚之所以替我办事，是因为她兄长十年前也在黑旗营里。今夜子时南渡口这局，他们拿黑玉作饵，实则是想把当年知情的最后一拨人连根拔起。”

苏晚闻言睫毛微颤，却很快稳住神色，看向沈照：“沈东家，留给我们的时辰不多了。顾府水榭暗库里还锁着周厉近三年的夹层账簿，此刻换防空档，正是潜入拿证的唯一机会；若你不愿节外生枝，也可以与我直接走水路摸去南渡口，先毁了他们的接应船。”

沈照将铜扣收回掌心，感受着那道冰凉的旧刮痕贴紧指骨。风灯里的火苗稳稳烧着，照亮了门外渐浓的夜雾。""".strip()
    warehouse_full_text = f"{showcase_excerpt.strip()}\n\n{warehouse_extra}" if showcase_excerpt.strip() else warehouse_extra

    tail_branch_text = """第三章 黑线捕头

铺门外的雨气混着铁甲锈味扑进堂屋。沈照没动柜台后的细刃，只将账房抽屉拉开半寸，抽出那本前年记旧货折损的蓝皮薄册，往柜面上一推。

“城守司要查封，沈某不敢拦。”他抬眼看着为首的捕头，语气平得像谈一笔寻常盐茶生意，“只是昨夜义庄的尸身若真牵扯北境旧案，这本老账带回衙门，怕得由城守大人亲自画押才好交差。”

那捕头目光在账册上顿了一息，又扫过一旁垂袖静立的顾行舟。刀鞘上那缕极细的黑线垂在虎口边，随着他拇指摩挲刀格微微晃动。

“顾公子倒清闲，一大早来沈家铺子品茶？”捕头皮笑肉不笑。

顾行舟轻掸袖口并不存在的灰：“城里商路要紧，沈东家的货若封了，顾家船行也得跟着误工。官爷拿了账册便请回吧，省得街坊看热闹，传出些不好听的风声。”

捕头哼了一声，抬手示意两名衙役抄走账册，临出门前却回头深深看了沈照一眼：“少东家脚底干净些。今晚城南风大，别乱跑。”

马蹄声才拐过街口，沈照便吹灭柜台上的残灯，抓起油布短氅绕进后院柴门。顾行舟在身后低唤了一声：“你真要一个人跟上去？”

“铺子留给你盯着。”沈照头也不回，脚步已踩进湿滑的后巷青石板，“那根黑线不是官衙的系法——是军中绑夜袭箭囊的死结。他们若不是城守司的人，这本账册绝不会进衙门证物房。”

雨丝又细细飘了下来。沈照沿着排水沟的屋檐影一路斜插过三条冷巷，鞋底避开积水洼，呼吸放得极轻。前面那名捕头果然谨慎，在十字街口绕了两圈，见无人尾随，挥手打发两名随行衙役把蓝皮账册送回衙门，自己却折身钻进城隍庙后一条早已荒废的死胡同。

胡同尽头是一间半塌的荒茶寮，门匾早已烂成半截。沈照贴着长满青苔的砖墙蹲下，借着木窗破洞往里望去。

茶寮里没有点灯，只有一只破铁盆里余着几点暗红炭火。捕头解下腰刀放在破桌上，对面阴影里坐着一个披斗篷的宽肩汉子，正将一叠盖着朱印的船单慢慢烤干。

“顾家的人盯紧了。”宽肩汉子的声音沙哑得像砂纸擦过铁片，“顾行舟那小子表面装糊涂，暗地里已经叫苏晚去查换防单。子时南渡口，只认青火，见红灯便动手——黑玉合不拢，就把姓沈的和姓苏的一并沉江。”

捕头冷哼一声：“那小子手里有半块顾字铜扣，今早在铺子里差点就露了底。周管事，钱幕僚那边当真稳妥？”

“盐仓里还有二十名旧部弩手，只要今晚灭了口，青石城没人敢翻十年前的旧账。”宽肩汉子抬手去接桌上的账册，炭火微光骤然舔过他的手腕——

沈照指节一紧，掌心铜扣硌进肉里。

原来顾行舟没骗他。可炭盆边那只伸出来接账册的手，袖口绣的，偏偏是顾家船行大管事才用的暗云纹！而那捕头嘴里的“旧部”，显然与十年前全军覆没的北境黑旗营脱不了干系。

茶寮里炭火啪地爆出一粒火星。沈照屏住呼吸悄然退回雨幕，心里已生出两条截然不同的破局之法。""".strip()

    gate_branch_text = """第三章 当街亮扣

铺门被踹开的那一记闷响，惊飞了屋檐下躲雨的三只灰雀。

沈照没有退到柜台后，反而迎着潮冷的晨风往前迈了半步。他指间夹起那枚尚带着掌心温度的铜扣，不偏不倚，正好举在门外长街斜射进来的天光里。

“官爷查账之前，沈某先请教一件事。”沈照声音不高，却清清楚楚传进了门外探头看热闹的街坊耳里，“昨夜城守司在义庄拒收的尸身，身上掉了这枚铜扣。官爷刀鞘上这缕黑线，怎么和铜扣背面的军印刮痕是一路货色？”

捕头按在刀柄上的五指骤然收紧。他身后的两名衙役面面相觑，显然没听懂这话，可捕头眼底掠过的那一丝杀机，却没能逃过沈照的眼睛。

“一派胡言！”捕头冷喝一声，反手按住刀格，“沈照，你勾结北境逆党，还敢当街攀咬官差，拿下！”

“慢着。”

顾行舟缓步走到门边，月白袖口一抬，将一枚刻着青石城商行总印的玉牌亮了出来，语气温雅却寸步不让：“城守大人昨日才在府上饮过顾某的茶，并未提起今晨要拿人。捕头若真奉了密令，不妨请城守司签押的火票出来，叫整条南街的掌柜们都开开眼。”

雨雾里，街对面「醉墨楼」二层的木窗轻轻合上了一半。窗缝撤回的那一刹，露出一截绣着暗青卷云的锦袍袖口。

捕头余光扫过那扇窗，喉结微动，终究没敢当街拔刀。

他盯着沈照指间的铜扣，压低嗓子，声音冷得像淬了冰：“少东家好胆色。只是这青石城的天黑得早，光靠嘴皮子，护不住你想护的人。”

话音未落，捕头挥手带人撤出铺门，马蹄溅起一街泥水，很快消失在湿漉漉的南街尽头。

堂屋骤然安静下来。顾行舟收回玉牌，脸色比方才白了三分：“你把暗案捅到了街面上，第三股势力今晚绝不会按原定规矩交人。苏晚此刻恐怕已经被他们盯死了。”

“他们本来就没打算守规矩。”沈照合拢五指，将铜扣攥进掌心，目光直直钉向对面醉墨楼紧闭的二楼木窗，“刚才合窗的人还没来得及下后街。他袖口露的是城守司幕僚才穿的暗青锦——若现在抄后梯截住他，就能一口咬住幕后主谋的咽喉。”

顾行舟眉尖一动，按住剑柄低声道：“醉墨楼里多半藏着护卫，强闯会彻底打草惊蛇。你若要去截人，我替你守住前街退路；或者我们立刻趁乱绕去南渡口，抢在他们转移苏晚前下手。”

晨雨未歇，青石街上寒意森森，留给沈照决断的时间，只有茶凉这一瞬。""".strip()

    # =========================================================================
    # Chapter 4 Mid-game Expansion Nodes (3 brand-new full chapters!)
    # =========================================================================
    ch4_gu_mansion_text = """第四章 夜探顾府账房

亥时刚过，城南夜巡的更梆声果真比平日早歇了半个时辰。

沈照与苏晚换上深色短打，借着顾行舟暗中留下的水榭偏门钥匙，贴着护院巡逻的灯影死角，无声翻入顾府西跨院。雨后的池塘浮着一层冷雾，水榭飞檐下只挂了一盏孤零零的纸灯笼，里头正是大管事周厉日常对账的书房。

“左边廊下有两个暗桩，呼吸很沉，不像普通家丁。”苏晚贴在太湖石阴影里，指尖轻点腰间短刃，“我去引开他们，你进内室找夹层账簿，一炷香内必须撤出。”

沈照按住她手腕，从怀里摸出一枚蘸了湿泥的小石子，手腕一抖，石子弹在东侧荷花缸沿上发出极轻的脆响。两名暗桩立刻提刀朝东廊摸去，沈照顺势自半开的雕花窗翻进内室。

书房内弥漫着一股极淡的松烟墨与铁锈味。紫檀书案上的船运总账做得天衣无缝，可沈照蹲下身，手指沿着书案底部暗榫一寸寸摸索，果然在最内侧触到一处微凸的铜机括。

咔哒一声轻响，暗格滑开，露出两本用油布包得严严实实的蓝皮密账，以及一方私刻的暗云纹铁印。

沈照借着窗外微弱的月光迅速翻开——密账里记的根本不是什么盐茶丝绸，而是整整三年来，周厉借顾家船行之名向北境私运精铁与军粮的清单！更触目惊心的是最后一页夹着的一张泛黄签条，上面盖着城守司钱幕僚与周厉的联名画押：

“黑旗营旧部余孽已清，尚余沈、顾二姓分藏双玉。若见黑玉现世，不惜代价尽数沉江。”

“啪嗒。”

窗外忽然传来一声极轻的瓦片碎裂声。沈照心头一凛，迅速将密账与铁印塞入怀中，刚要抽身，门扉却轰然被人一脚踹开！

火把骤亮，周厉满脸横肉在火光里扭曲变形，手中提着一柄厚背鬼头刀，身后涌进十余名持弩汉子：“好个沈家小掌柜！公子爷处处替你遮掩，你倒敢摸进顾府偷老子的命根子！”

千钧一发之际，梁上骤然落下一道墨青身影。苏晚双刃翻飞，刀光斩断最前排两支弩箭，反手一把石灰扬进门廊，低喝道：“沈照，走水门！”

沈照反手掀翻紫檀书案挡住第二波箭雨，与苏晚破窗跃入冰冷的水榭暗渠。身后喊杀声与铜锣声瞬间炸响整个顾府西院——密账已拿到手，周厉狗急跳墙之下，今晚必会在顾家船坞提前灭口！""".strip()

    ch4_reed_ambush_text = """第四章 芦苇渡暗网

离开荒茶寮时，夜色已经彻底沉了下去。

沈照没有直接孤身去赌南渡口的生死，而是先绕回半条街外的米行后巷，敲响了三长两短的木门——那是顾行舟约好的紧急联络暗号。门开得很快，顾行舟披着未干的长衫站在灯影里，看见沈照满身泥水，神色顿时凝重。

“周厉勾结了黑线捕头，今晚子时南渡口只认青火，见红灯便格杀勿论。”沈照开门见山，把荒茶寮里看到的暗云纹与原话一字不差道出，眼睛却紧盯着顾行舟，“顾行舟，那是你顾家船行的大管事。你现在告诉我，这局到底是你清门户，还是你唱双簧？”

顾行舟握着茶盏的手猛地一震，滚烫茶水溅在虎口上却浑然不觉。片刻后，他竟低低笑了一声，笑意里满是森寒：“好一个周厉，替我父亲管了二十年船行，竟早成了钱幕僚养在顾家的毒蛇。沈照，你肯来告诉我，说明你至少还愿意赌我三分。”

他转身从暗橱里取出一套黑漆水靠与一包硫磺铜末，重重拍在桌上：“既知他们只认青火，今夜便由我带亲信封死官道，你提前半个时辰潜进上游芦苇荡。只要看见船坞动静，你放青火乱他们阵脚，我带人从背后断了钱幕僚的援兵！”

亥时三刻，江风卷着冷雾漫过南渡口。沈照伏在冰冷的芦苇荡深处，借着枯苇缝隙望去，果然看见三艘吃水极深的乌篷船正停在顾家船坞暗闸口。

栈道微光下，苏晚被反绑着双手押在船头，嘴角带血，眼神却仍冷得像刀。周厉站在船篷边，正从一名穿暗青锦袍的瘦高文士手里接过一只铜匣——那文士腰间悬着的，赫然是城守司幕僚的鎏金铁牌！

“周管事，黑玉拿齐之后，城南旧盐仓里的那批黑旗营旧部也得顺手清理干净。”瘦高文士声音阴柔，“大人说了，死人才能守住十年前的秘密。”

周厉狞笑点头，正要下令开闸，沈照身旁却忽然响起极轻的涉水声。他回首一看，只见一名左臂带伤的黑衣汉子正伏在苇丛里，刀鞘上赫然也缠着一缕黑线——正是白日里那名捕头！

可此刻那捕头死死盯着栈道上那名钱幕僚，眼底竟燃着近乎癫狂的恨意，压低嗓子对沈照咬牙吐出四个字：“他们骗了我。”

沈照指尖扣紧风灯细刃，瞬间明白过来：黑旗营旧部根本是被城守司利用的弃子！眼下两条路摆在眼前——立刻放出青火与顾行舟里应外合在渡口当场破局，或是借这名倒戈捕头之手，顺藤摸瓜直捣城南旧盐仓与顾家船坞，把整条黑线连根拔起！""".strip()

    ch4_teahouse_duel_text = """第四章 醉墨楼截暗线

沈照冲出铺门时，对街醉墨楼二楼那扇木窗刚刚合严。

他甚至没走正门大堂，脚尖在街边湿滑的栓马桩上一点，借力攀上二楼挑檐，顺着雨槽几步绕到后廊，抬脚踹开了挂着“听雨阁”木牌的厢房门！

木门炸裂的瞬间，一道凌厉剑风已迎面劈来。

厢房里茶香未散，那名身着暗青锦袍的中年文士正要推开后窗遁走，身前两名扮作茶客的精悍护卫已双双拔刀拦住去路。沈照手中旧风灯横格，灯柄暗藏的细刃弹鞘而出，当啷一声震偏左侧钢刀，顺势旋身贴进内门。

“钱幕僚好雅兴，大清早躲在茶楼里看城守司拿人？”沈照冷笑，手腕翻转，细刃贴着另一名护卫肋下掠过，挑断其腰带，逼得两人阵脚大乱。

暗青锦袍的钱幕僚脸色骤冷，反手从袖中抖出一柄折扇，扇骨竟是精钢所铸，带着凌厉劲风直点沈照咽喉：“一个小小的旧货铺掌柜，竟敢坏城守司大事，留你不得！”

狭小厢房内茶盏碎裂满地。钱幕僚身法阴毒，招招专攻要害；沈照凭借多年在青石城暗巷练出的贴身短打寸步不让，硬是借着掀翻的八仙桌逼退对方三步。眼看楼下顾行舟已带着商行护院围住后巷，钱幕僚心知恋战必败，反手甩出三枚淬毒铁蒺藜，纵身撞破后窗跃上相邻屋脊！

沈照挥氅扫落铁蒺藜，细刃疾探，虽没留住人，却硬生生从钱幕僚腰间削落半截绣带与一块断成两半的青玉私印！

顾行舟随后踏上二楼，看着满地狼藉和沈照掌心那半块沾血的青玉私印，脸色凝重到了极点：“这是钱幕僚的贴身私印，背面刻着‘南盐仓甲字库’。你当街截了他，他今晚必定会提前调动城南旧盐仓里的暗桩，连夜把苏晚与黑玉一起转移！”

沈照吹了吹细刃上的雨珠，将半块私印收进怀里，眼底寒光更盛：“他跑得了和尚，跑不了庙。盐仓里关着的，八成不只是黑玉——还有当年黑旗营案子活下来的证人。”

风声自破窗灌入，吹得满室残纸翻飞。城南旧盐仓与顾家水运船坞已双双暴露在明面，一场避无可避的决战正在逼近。""".strip()

    # =========================================================================
    # Classic Chapter 4 Nodes (Preserved 100% ID compatibility + onward hooks!)
    # =========================================================================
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

苏晚站在潮湿的木栈道边，望着江面渐散的青烟，神色头一次松动下来：“两半黑玉合璧，内侧果然浮出了城隍庙地宫的暗纹。密诏的下落，你打算现在去启封吗？”

沈照将已熄灭的旧风灯轻轻放在栏杆上，目光越过微亮的江雾，看向身后同样沉默的顾行舟。

“祖父说过，黑玉离手，别信笑脸。”他收起严丝合缝的黑玉，声音平淡却再无迷惘，“但今夜之后，青石城的账，该由活下来的人一笔笔算清楚。”""".strip()

    ch4_good_end_text = """第四章 江雾双刃

子时江雾锁住了整条南渡口。沈照与苏晚依着旧货栈里商议的退路，没有从正面灯火处露面，而是踩着半浸在江水里的旧木排，悄无声息摸到了栈道底侧。

远岸同时燃起了青绿与赤红两簇火把。

“顾行舟说过，别信口令，先看火光。”苏晚低声贴近木柱，目光如鹰，“赤红那簇周围脚步杂乱，像是诱兵；青绿火把下只停着一艘乌篷船，但吃水极深。”

沈照没有赌哪一盏是真。他摸出火折子，点燃一捆浸了桐油的芦苇，顺着江风甩向赤红火把旁的货垛。火势借风骤起，岸上埋伏的十余名黑衣人顿时阵脚大乱。

趁着火光映红半边江雾，沈照与苏晚一左一右跃上青火乌篷船。船舱里并无顾家黑玉，只有一名蒙面头目正准备将半箱账册沉江。

刀刃交击三合，蒙面人见讨不到便宜，竟反手击穿船底木板，借着浑浊江水遁入暗流。沈照拼着左肩挨了一记掌风，硬是从半沉的舱室里捞出那只浸湿的铁盒——里面赫然躺着沈家失窃的那半块黑玉，以及一封盖着顾家船行印记的船坞调货单。

岸上马蹄声由远及近，顾行舟带着家丁赶到渡口，看着浑身湿透的沈照与苏晚，眼底掠过一丝极难察觉的复杂。

“人救回来了？”他问。

“救回来了。”沈照按住隐隐作痛的肩头，不动声色将那张船行调货单扣在掌心深处，“只是放跑了正主。顾行舟，这出戏，还没唱完——调货单上写着，剩下的货和人，丑时前都在顾家船坞。”

江风卷着未散的硝烟吹过青石城南。黑玉寻回了一半，人也活着走出了南渡口——若就此止步，仍是一段余波未平的江湖佳话；若顺着调货单直杀顾家船坞，真正的黑手便再无处遁形。""".strip()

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

天亮前，沈照背起行囊离开青石城，一路向北。他知道，真正的黑旗营旧案，远在千里之外的风雪里等着他独自去查。""".strip()

    ch4_bad_end_text = """第四章 红灯沉江

子时江雾太厚，厚得连风灯的光都照不出三步远。

听见栈道尽头传来疑似苏晚的闷哼声，沈照心神微乱，终究没有等第二簇火光亮起，便循着那盏孤零零的赤红灯笼冲上了木栈道。

脚刚踩实第三块木板，身后便传来铁链绷紧的绞盘声。

红灯骤灭。四面八方同时亮起十二支火把，将整段窄窄的木栈道围得水泄不通。刀鞘缠黑线的捕头缓步从雾里走出，手里拎着一条沾水的墨青发带——却根本不见苏晚的人影。

“少东家重情义，果然好猜。”捕头轻笑一声，挥手示意弩手上弦，“钱大人怕你死得不明白，特意让在下带句话：黑玉在谁手里不重要，只要姓沈的不再查下去，青石城便能太平。”

沈照背靠冰冷江雾，灯柄细刃在火光里泛起最后一抹寒芒。他明白自己踩中了最致命的诱饵——没有摸清青火暗号，也没有拆穿城中内鬼，便孤身闯进了死局。

箭雨破雾而来，风灯坠入漆黑江面，火光挣扎了一瞬，便被涌上来的潮水彻底吞没。

青石城的夜雨重新落了下来，像是从未发生过任何事。""".strip()

    # =========================================================================
    # Chapter 5 Climax Arcs (3 brand-new epic chapters!)
    # =========================================================================
    ch5_ferry_siege_text = """第五章 血战顾家船坞

丑时刚到，青石城南的顾家水运大船坞灯火通明，十余只桐油火盆将漆黑江面照得一片赤红。

巨大的木制闸门正嘎吱作响地缓缓升起，一艘三层楼船已张开半帆。甲板上，大管事周厉一身铁甲外罩暗云纹斗篷，手里提着一只沉甸甸的乌木匣，身旁站着面色阴冷的城守司钱幕僚；几名黑衣力士正将几箱沉重的铁皮账箱往船舱里抬。

“开闸！”周厉嘶声大吼，“只要出了青石江口，任他顾行舟有天大本事也追不上！”

话音未落，闸门顶梁阴影里骤然掠下一道深青人影！

沈照凌空翻落，手中风灯细刃化作一道寒芒，精准斩断绞盘主索！粗如儿臂的麻绳崩断回弹，重逾千斤的木闸门轰然砸回江面，激起三丈雪白水柱，硬生生将楼船堵死在船坞内港！

“周厉！你的船今晚出不了港！”沈照稳稳落在船头望楼上，抖手将怀里那本从顾府暗库夺出的北境军粮密账高高扬起，“三年前私运军铁、构陷黑旗营的账册就在这里，岸上顾家所有船工与城守司巡兵都听得清清楚楚！”

岸边骤然响起整齐的脚步与铁甲碰撞声。顾行舟身披雪白大氅，手举青石城商行总印与城守手谕，率领数十名顾家亲信与被连夜惊动的府兵彻底封死了船坞陆路出口！

“周管事，”顾行舟声音冷得像冬江寒冰，“你用顾家的船运逆赃，还想嫁祸沈家与我顾氏，真当这青石城是你一手遮天？”

甲板瞬间大乱！周厉知道退路已绝，暴吼一声提着鬼头刀扑向沈照，刀风卷着火星劈头盖脸斩落。与此同时，苏晚自船舷暗影里破水而出，墨青劲装滴着冰冷江水，双刃如电直取钱幕僚咽喉！

火光映红了半边夜空。刀锋相交的铿锵声混着江浪轰鸣，震得整座木栈道都在发颤。

周厉招式大开大阖，力道惊人，震得沈照虎口发麻；可沈照借着船头狭窄地形游走卸力，瞅准周厉收刀换气的一瞬，将那枚一直握在掌心的顾字铜扣猛地打进他膝弯！周厉痛呼跪地，苏晚回身一脚踢飞他手中鬼头刀，冰冷刃尖稳稳抵住周厉咽喉！

另一侧，钱幕僚见大势已去，竟狂笑着抓起火把扑向船舱桐油桶，试图拉着所有人同归于尽——却被一支不知从何处射来的黑羽短箭精准钉穿手腕！

箭尾绑着一缕极细的黑线。

高高的栈道屋脊上，那名白日踹门的捕头缓缓收弓，摘下官帽露出一张布满北境刀疤的沧桑脸庞，遥遥朝沈照抱了一拳：“黑旗营旧部裴烈，欠沈家老爷子一条命。钱贼交给我押去城守府，两半黑玉，都在周厉怀里那个乌木匣中。”

火势渐渐被船工扑灭。沈照打开乌木匣，只见两半漆黑温润的古玉静静躺在丝绒之上，刚一合拢，严丝合缝间竟透出一行极细的金纹——直指青石城北，城隍庙正殿之下的秘密石室！""".strip()

    ch5_salt_depot_text = """第五章 旧盐仓夜审

城南旧盐仓早已废弃十年，高墙外杂草齐腰，夜风穿过破败的通风口发出呜咽般的呼啸。

沈照握着从醉墨楼削下的半块青玉私印，与顾行舟、苏晚摸到盐仓后门。还未推门，门轴却自己吱呀一声从里头拉开了——门口站着的不是持弩伏兵，而是白日里刀鞘缠黑线的捕头裴烈，身后跪着七八名满身旧伤的汉子，每个人腕间都系着同样的黑线。

“少东家不必拔刀。”裴烈将腰刀当啷一声扔在青石地上，声音沙哑如铁，“钱幕僚半个时辰前派人送来假令，说要我们子时灭口后立刻焚仓。我留了个心眼截住信使，才知他连我们也准备一并烧死在盐仓里！”

盐仓内点起几盏昏黄油灯。沈照走进阴潮的盐堆间，才赫然发现墙角暗格里供着一块没有刻字的漆黑木牌，下面压着一只生锈的铁皮军筒。

裴烈苦笑一声，亲手打开军筒，取出一卷边角焦黄的丝帛——正是十年前北境黑旗营失踪的《三百旧部名录》！

“十年前北境大捷前夜，黑旗营三百弟兄被人断了粮草、泄了行军图，一夜之间几乎全军覆没。”裴烈眼眶发红，声音发抖，“老将军临死前把先帝密诏拆作两半藏进黑玉，托付给两位过命的文武亲信隐姓埋名带回江南——一位是你的祖父沈老爷子，另一位，便是顾公子的父亲。”

苏晚浑身剧震，短刃险些脱手：“我兄长……我兄长也是黑旗营的斥候！难怪当年报丧文书上连尸骨下落都写得含糊不清！”

顾行舟闭上眼，良久才缓缓呼出一口浊气，看向沈照：“家父这些年闭门称病，正是因为察觉钱幕僚与周厉早已盯上了黑玉。他怕牵连你我两家，才始终不肯把真相全盘托出。”

话音未落，盐仓高墙外骤然响起急促的马蹄与弓弦拉动声！

“裴烈！你好大的胆子，敢背主私通逆党！”钱幕僚尖利的声音穿透夜雨，“放火箭！今夜把这旧盐仓连人带名录烧成白地！”

十几支火箭带着刺耳尖啸破空落下，瞬间点燃了盐仓干燥的木梁！

浓烟滚滚而起。裴烈猛地抓起地上长刀，率领黑旗营旧部迎着箭雨冲向正门断后，回头朝沈照大喝：“少东家！带着名录和苏姑娘走暗道去城隍庙！周厉抢走的那半块黑玉刚被顾家船坞截回，天亮前去地宫合璧密诏——替三百弟兄讨个公道！”

热浪扑面而来。沈照一把将《黑旗营旧名录》塞入贴身衣襟，与苏晚、顾行舟借着盐仓排水暗渠杀出重围，直奔青石城北的城隍庙！""".strip()

    ch5_imperial_vault_text = """第五章 城隍庙地宫

天色将明未明，青石城笼在一层铁青色的晨雾里。

城隍庙正殿早已年久失修，神像斑驳剥落。沈照依着合璧黑玉内侧浮现的暗纹，拨开供桌后半块松动的青砖，将严丝合缝的黑玉缓缓嵌入石壁凹槽。

沉闷的机括转动声自地底传来，供桌侧后方的石板悄然向内滑开，露出一道湿冷幽深的石阶。

沈照提着旧风灯走在前头，苏晚持刃断后，顾行舟紧随其侧。石阶尽头是一间不过两丈见方的密室，正中石案上没有金银珠宝，只有一只封着火漆的紫檀诏匣，以及一封压在镇纸下的素白信笺——信封上熟悉的苍劲笔迹，正是沈照已故祖父的亲笔！

沈照指尖微颤，先拆开了祖父留下的家书：

“照儿亲启：见此信时，双玉已合，说明城中暗鬼终究坐不住了。黑玉所守密诏，乃先帝亲笔查办北境克扣军粮大案之密旨，牵连京中权贵与江南漕运巨蠹，一旦公开，虽可雪黑旗营三百冤魂之耻，却也必招来雷霆反扑。祖父一生唯愿你平安，是以留你自由抉择：若欲公道昭雪，便携密诏与名录直呈巡按御史，替亡魂争一口青天；若见朝堂浊浪太深，亦可焚诏留名、远走江湖，莫要为前人旧债赔上性命。”

密室里静得只听见风灯灯芯轻微的爆响。

苏晚站在石案另一侧，看着紫檀诏匣里那卷盖着玉玺朱印的明黄密诏，又看了一眼并列在旁的《黑旗营旧名录》，喉间微微发紧：“十年了……兄长临走前说，等北境打完这一仗，就回江南开一间茶铺。可他连个墓碑都没留下来。”

顾行舟缓缓走上前，神色是从未有过的肃穆与清澈：“周厉与钱幕僚已被拿下，城守大人此刻正候在府衙外，巡按御史的官船辰时便会靠岸青石码头。沈照，顾家愿以百年基业作保，陪你把这份密诏亲手呈上去；但若你决意不涉朝堂深水，我也绝不拦你——我替你把青石城的烂摊子顶下来，你与苏晚趁晨雾出城，从此天高海阔。”

两道截然不同的命运，就静静躺在旧风灯温暖的光晕里。

石阶上方，第一缕破晓天光已经刺穿了城隍庙残破的屋顶。青石城的雨，终于彻底停了。""".strip()

    # =========================================================================
    # Chapter 6 Grand Finales (2 brand-new climactic endings!)
    # =========================================================================
    ch6_grand_truth_text = """第六章 沧澜重明

辰时的朝阳刺破江面最后一层薄雾时，青石城南码头挤满了闻讯而来的百姓与商行掌柜。

巡按御史的官船稳稳靠岸。沈照没有穿华服，依旧是一身洗得发白的深青粗布直裰，手里拎着那盏陪他走过整夜风雪雨雾的旧铜柄风灯。他一步步踏上官船跳板，将紫檀诏匣、合璧黑玉、北境军粮密账与《黑旗营旧名录》，一并呈上了巡按御史的案头。

“草民沈照，替北境黑旗营三百亡魂、替十年前蒙冤身死的将士，请大人开匣验诏。”

诏匣火漆当众启封，先帝朱批与玉玺印文在晨光下清晰如昨。跪在甲板一侧的钱幕僚与周厉面如死灰，裴烈率着仅存的七名黑旗营老兵面向北方重重叩首，泣不成声。

短短半月，江南漕运与北境旧案连根拔起，当年克扣军粮、私通外敌的幕后巨蠹尽数伏法。青石城南重修了黑旗营英烈碑，苏晚亲手将兄长的名字刻在最上方，立碑那日晴空万里，江风清冽得像洗过一般。

重阳前夕，城西那间旧货铺重新挂起了招牌。

顾行舟提着两坛新酿的桂花酒跨进门槛，月白长衫上再无半点阴郁疲惫，笑着往柜台上一放：“沈大掌柜，巡按大人前日还夸你沉稳有将门遗风，问你愿不愿意入京谋个实缺呢。”

沈照正在擦拭那盏旧铜柄风灯，闻言头也没抬：“京城风太大，吹不稳我这盏小灯。倒是你顾家船行新开的北路航线，账目别再叫外人经手了。”

门廊下，苏晚将擦净的短刃归鞘，抬眼望向檐外澄澈的秋空，唇角罕见地扬起一丝极淡的笑意：“对了，刚收到北境裴烈寄来的信——他说边关之外还有一桩旧事没查清，问我们明年开春，要不要结伴走一趟。”

沈照收起布巾，抬眼看向窗外明朗天光，又看向身旁并肩而立的两人。

雨夜已过，沧澜重明。这一次，无论前路是江湖还是远山，他都不再是一个人提灯独行。""".strip()

    ch6_lone_blade_text = """第六章 孤灯北行

密室里的风灯火苗轻轻一晃。

沈照看着那卷明黄密诏，沉默了足足一炷香，终究伸手取过火折子，在苏晚和顾行舟错愕的目光里，将紫檀诏匣里那份足以牵连京中数位重臣的密诏抄本，亲手送进了灯焰之中。

明黄的纸页卷曲焦黑，化作一捧滚烫灰烬。

“你疯了？！”苏晚脱口而出，手指猛地攥紧短刃，“那是能给三百弟兄翻案的凭据！”

“能翻案的不是一张压了十年的死纸，是活人手里的刀和账。”沈照声音低沉而清醒，将真正记着罪证的《黑旗营旧名录》与周厉私运军铁的实账稳稳扣在掌心，递给顾行舟一半，“钱幕僚和周厉勾结贪墨的实罪，足够巡按御史把青石城这窝毒蛇连根拔掉，不必拿你我三人的命去赌京城那些大人物的良心。”

他抬头望向苏晚，目光平静却炽热：“你兄长当年盼的，是你能平平安安活着，不是让你为了旧账埋骨在诏狱里。名录上剩下的那些债主，朝廷不敢动、不愿动的，我们自己一笔笔去江湖上讨。”

苏晚怔在原地，眼中冰霜一点点融开，良久才极轻地点了点头：“好。这笔账，我们自己算。”

顾行舟看着手中厚重的账册，长叹一声，郑重朝沈照拱手一揖：“你比我活得明白。青石城的善后交给我，顾家船行永远为你留一艘顺风船。一路保重。”

辰时三刻，晨雾尚未散尽。青石城北门缓缓洞开，一青一墨两道身影并肩走出长街，身后是渐渐苏醒的喧闹古城，身前是烟波浩渺的万里江湖。

旧风灯挂在行囊一侧，随着马蹄轻晃。

世间未必处处有青天，但只要手里还有一盏灯、身边还有一把同行的刃，这漫漫长夜，便总有走穿的一天。""".strip()

    # =========================================================================
    # Build All 16 StoryBranchNode Objects
    # =========================================================================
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
        text=warehouse_full_text,
        summary="雨停后三人在城西旧货栈秘会，苏晚交出城守司换防暗单，顾行舟坦言周厉与城守司钱幕僚勾结，揭开顾府暗库与水路夜袭两条破局路。",
        ambience_preset="rain_night",
        status="completed",
        trust_status="pass",
        quality_summary=evaluation_summary,
        blind_summary="原创示范分岔 · 节奏克制、人物声口稳定",
        source_run_id=source_run_id,
        relationships=[
            StoryRelationshipState(character_name="苏晚", role_tag="顾家客卿", trust=2, tension=5, mood="审慎同盟", note="交出城守司换防暗单，愿与你潜查或水路同行"),
            StoryRelationshipState(character_name="顾行舟", role_tag="青石城旧友", trust=1, tension=5, mood="暂时结盟", note="道破船行内鬼周厉与钱幕僚暗线"),
            StoryRelationshipState(character_name="青石城局势", role_tag="全城警戒", trust=0, tension=6, mood="暗流涌动", note="城南夜巡已提前半个时辰撤岗"),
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
                end_paragraph=6,
                focus_characters=["沈照", "苏晚", "顾行舟"],
                camera_note="中远景缓慢推镜：冷月照湿石板，虚掩木门透出豆大灯火",
                audio_note="雨停屋檐滴水声、木门轻吱呀声",
                media=_media("/static/theater/scene-warehouse.jpg"),
            ),
            StoryVisualBeat(
                beat_id="beat_wh_2",
                label="第二幕 · 换防暗单与顾府内线曝光",
                start_paragraph=7,
                end_paragraph=99,
                focus_characters=["沈照", "顾行舟", "苏晚"],
                camera_note="低机位特写：火光摇曳，镜头转向雾锁南渡口意象",
                audio_note="低沉弦乐铺底、远处江雾风声",
                media=_media("/static/theater/scene-ferry.jpg"),
            ),
        ],
        choices=[
            StoryChoiceOption(
                id="ch4_wh_mansion",
                title="夜探顾府账房 · 趁换防空档窃取密账铁证",
                tone_tag="长篇主线",
                hook_excerpt="借城守司提前撤岗的半个时辰，与苏晚潜入顾府水榭暗库，直取大管事周厉的军粮夹层密账！",
                character_focus=["沈照", "苏晚"],
                consequences=["获取核心铁证：北境军粮密账", "开启第 5 章血战船坞与终章大结局"],
                stat_effects=["苏晚 · 信任 +2", "解锁第 5–6 章长篇主线"],
                preview_image_url="/static/theater/scene-warehouse.jpg",
                child_node_ids=["node_ch4_gu_mansion"],
            ),
            StoryChoiceOption(
                id="ch4_wh_ally",
                title="水路潜袭 · 与苏晚放火破渡口埋伏",
                tone_tag="稳健追查",
                hook_excerpt="不赌青红双火真假，踩着江边木排潜近乌篷船，一把桐油火打乱岸上埋伏，并可继续追击船坞。",
                character_focus=["沈照", "苏晚"],
                consequences=["保住苏晚并夺回半块黑玉", "可达成 GOOD END 或继续深入第 5 章"],
                stat_effects=["苏晚 · 信任 +2", "可续写至第 5 章"],
                preview_image_url="/static/theater/scene-ferry.jpg",
                child_node_ids=["node_ch4_warehouse_ally"],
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
        text=tail_branch_text,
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
            "❖ 已满足隐藏真结局与长篇暗网线开启条件！",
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
                id="ch4_tail_reed_ambush",
                title="芦苇渡暗网 · 先通气顾行舟再摸清全盘内幕",
                tone_tag="长篇主线",
                hook_excerpt="把暗云纹与青火暗号告诉顾行舟，提早潜入上游芦苇荡，意外撞见倒戈的黑线捕头！",
                character_focus=["沈照", "顾行舟", "苏晚"],
                consequences=["策反黑旗营旧部捕头", "直通第 5–6 章终极真结局"],
                stat_effects=["顾行舟 · 信任 +2", "解锁第 5–6 章长篇高潮"],
                preview_image_url="/static/theater/scene-ferry.jpg",
                child_node_ids=["node_ch4_reed_ambush"],
            ),
            StoryChoiceOption(
                id="ch4_true_green_fire",
                title="✦ 偷换青火 · 反制船行内鬼并合璧黑玉",
                tone_tag="隐藏真结局",
                hook_excerpt="凭荒茶寮听来的‘只认青火’与暗云纹铁证，以假青火当场钓出周厉并合璧双玉！",
                character_focus=["沈照", "苏晚", "顾行舟"],
                consequences=["救出苏晚", "两半黑玉合璧", "解锁 TRUE END · 01 并可继续探地宫"],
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
                preview_image_url="/static/theater/scene-tail.jpg",
                child_node_ids=["node_ch4_gu_betrayal"],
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
        text=gate_branch_text,
        summary="沈照当街亮出铜扣戳破黑线捕头来历，顾行舟亮商行玉牌压住场面；对面醉墨楼悄然合窗，城守司幕僚暗线被迫提前暴露。",
        ambience_preset="dawn_tension",
        status="completed",
        trust_status="pass",
        quality_summary="高张力正面交锋分支，人物台词锋利克制，全城警戒度飙升。",
        blind_summary="平行分支示范 · 正面掀桌路线",
        source_run_id=source_run_id,
        relationships=[
            StoryRelationshipState(character_name="苏晚", role_tag="顾家客卿", trust=1, tension=8, mood="处境危急", note="暗案捅到明面，敌人可能提前动手"),
            StoryRelationshipState(character_name="顾行舟", role_tag="青石城旧友", trust=1, tension=7, mood="被迫入局", note="当街亮玉牌护你，但也对你打乱节奏心存戒备"),
            StoryRelationshipState(character_name="青石城局势", role_tag="全城警戒", trust=0, tension=9, mood="剑拔弩张", note="醉墨楼暗青锦眼线已惊动幕后人"),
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
                label="第二幕 · 醉墨楼合窗暗线现形",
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
                id="ch4_gate_teahouse",
                title="醉墨楼截暗线 · 破门硬撼暗青锦幕僚",
                tone_tag="长篇主线",
                hook_excerpt="趁茶楼二楼的暗青锦尚未脱身，抄后梯翻窗直闯听雨阁，从幕僚腰间硬夺城守私印！",
                character_focus=["沈照", "顾行舟"],
                consequences=["截获城守私印残片", "锁定城南旧盐仓巢穴并开启第 5 章"],
                stat_effects=["新线索：城守私印残片与盐仓令", "解锁第 5–6 章长篇线"],
                preview_image_url="/static/theater/scene-gate-confront.jpg",
                child_node_ids=["node_ch4_teahouse_duel"],
            ),
            StoryChoiceOption(
                id="ch4_gate_water_raid",
                title="借乱奇袭 · 趁夜色从水路抢攻渡口",
                tone_tag="稳健追查",
                hook_excerpt="敌方已被当街惊动，沈照反其道而行，与苏晚汇合后从水路纵火破局。",
                character_focus=["沈照", "苏晚"],
                consequences=["抢回半块黑玉", "可达成 GOOD END 或追杀船坞"],
                preview_image_url="/static/theater/scene-ferry.jpg",
                child_node_ids=["node_ch4_warehouse_ally"],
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

    # =========================================================================
    # Chapter 4 New Mid-Game Nodes
    # =========================================================================
    node_ch4_gu_mansion = StoryBranchNode(
        node_id="node_ch4_gu_mansion",
        parent_id="node_ch3_warehouse",
        chapter_number=4,
        title="夜探顾府账房",
        chapter_subtitle="第四章 · 暗库夺证线",
        branch_label="长篇主线 · 顾府潜行",
        choice_id="ch4_wh_mansion",
        choice_title="夜探顾府账房 · 趁换防空档窃取密账铁证",
        variant_index=1,
        text=ch4_gu_mansion_text,
        summary="沈照与苏晚潜入顾府水榭暗库，在书案暗格中盗得周厉与钱幕僚私运北境军粮的夹层密账，激战突围后直逼顾家水运船坞。",
        ambience_preset="rain_night",
        status="completed",
        trust_status="pass",
        quality_summary="高张力潜行夺证章，苏晚联手破围，拿到扳倒幕后黑手的铁证。",
        blind_summary="长篇主线第 4 章 · 解锁核心铁证「北境军粮密账」",
        source_run_id=source_run_id,
        relationships=[
            StoryRelationshipState(character_name="苏晚", role_tag="生死搭档", trust=4, tension=4, mood="并肩破围", note="挥刃替你挡箭断后，共闯水榭暗渠"),
            StoryRelationshipState(character_name="顾行舟", role_tag="青石城旧友", trust=2, tension=5, mood="暗中策应", note="暗中交出偏门钥匙，准备在船坞收网"),
            StoryRelationshipState(character_name="青石城局势", role_tag="一触即发", trust=1, tension=9, mood="铜锣震夜", note="周厉发现密账失窃，正赶往船坞连夜启航"),
        ],
        clues=[clue_button, clue_jade, clue_letter, clue_roster, clue_grain_ledger],
        consequence_notices=[
            "❖ 核心物证入手：北境军粮密账（周厉 × 钱幕僚画押）",
            "❖ 苏晚信任大幅提升 +2 · 船坞决战已开启！",
        ],
        media=_media("/static/theater/scene-warehouse.jpg"),
        choices=[
            StoryChoiceOption(
                id="ch5_from_mansion_siege",
                title="截杀顾家船坞 · 携密账当众掀翻周厉楼船",
                tone_tag="巅峰决战",
                hook_excerpt="周厉正欲趁夜开闸外逃！与顾行舟陆水合围，斩断闸索，在火光中夺回双玉！",
                character_focus=["沈照", "苏晚", "顾行舟"],
                consequences=["正面击溃周厉", "双半黑玉合璧并开启第 6 章终极结局"],
                stat_effects=["进入第 5 章高潮：血战顾家船坞"],
                preview_image_url="/static/theater/scene-ferry.jpg",
                child_node_ids=["node_ch5_ferry_siege"],
            ),
            StoryChoiceOption(
                id="ch5_from_mansion_salt",
                title="先抄城南旧盐仓 · 救出黑旗营旧部证人",
                tone_tag="暗线溯源",
                hook_excerpt="密账末尾提到了城南旧盐仓里的黑旗营活口——先拿名录再算总账！",
                character_focus=["沈照", "苏晚", "顾行舟"],
                consequences=["揭开十年前黑旗营冤案全貌", "取得《黑旗营旧名录》"],
                stat_effects=["进入第 5 章：旧盐仓夜审"],
                preview_image_url="/static/theater/scene-tail.jpg",
                child_node_ids=["node_ch5_salt_depot"],
            ),
        ],
    )

    node_ch4_reed_ambush = StoryBranchNode(
        node_id="node_ch4_reed_ambush",
        parent_id="node_ch3_tail",
        chapter_number=4,
        title="芦苇渡暗网",
        chapter_subtitle="第四章 · 暗网布控线",
        branch_label="长篇主线 · 策反破局",
        choice_id="ch4_tail_reed_ambush",
        choice_title="芦苇渡暗网 · 先通气顾行舟再摸清全盘内幕",
        variant_index=1,
        text=ch4_reed_ambush_text,
        summary="沈照向顾行舟摊牌并提前潜伏上游芦苇荡，亲眼见证钱幕僚与周厉交易，更意外遇上察觉自己沦为弃子的黑线捕头裴烈暗中倒戈。",
        ambience_preset="river_fog",
        status="completed",
        trust_status="pass",
        quality_summary="多线交汇悬疑大章，旧友冰释、反派倒戈，铺开第 5 章双线决战。",
        blind_summary="长篇主线第 4 章 · 策反黑线捕头裴烈",
        source_run_id=source_run_id,
        relationships=[
            StoryRelationshipState(character_name="苏晚", role_tag="待救同盟", trust=3, tension=7, mood="静待时机", note="虽被缚船头却冷静寻机反杀"),
            StoryRelationshipState(character_name="顾行舟", role_tag="铁血盟友", trust=4, tension=4, mood="彻底信任", note="与你定下青火合围之计，清理顾府门户"),
            StoryRelationshipState(character_name="青石城局势", role_tag="反客为主", trust=2, tension=8, mood="合围已成", note="黑线捕头裴烈暗中倒戈，钱幕僚陷入重围"),
        ],
        clues=[clue_button, clue_jade, clue_letter, clue_green_fire],
        consequence_notices=[
            "❖ 顾行舟彻底信任于你 · 信任升至 +4",
            "❖ 关键变数：黑线捕头裴烈暗中倒戈！",
        ],
        media=_media("/static/theater/scene-ferry.jpg"),
        choices=[
            StoryChoiceOption(
                id="ch5_from_reed_siege",
                title="燃青火斩闸索 · 与顾行舟内外夹击顾家船坞",
                tone_tag="巅峰决战",
                hook_excerpt="就地放青火为号，杀上楼船斩断闸索，联手顾行舟与倒戈捕头一网打尽！",
                character_focus=["沈照", "苏晚", "顾行舟"],
                consequences=["生擒周厉与钱幕僚", "两半黑玉合璧并开启城隍庙地宫"],
                stat_effects=["进入第 5 章高潮：血战顾家船坞"],
                preview_image_url="/static/theater/scene-true-dawn.jpg",
                child_node_ids=["node_ch5_ferry_siege"],
            ),
            StoryChoiceOption(
                id="ch5_from_reed_salt",
                title="随裴烈直扑旧盐仓 · 抢在灭口前保住三百名录",
                tone_tag="暗线溯源",
                hook_excerpt="钱幕僚已下令焚烧旧盐仓里的黑旗营旧部！先去夺下《黑旗营旧名录》！",
                character_focus=["沈照", "苏晚", "顾行舟"],
                consequences=["保住十年前铁证名录", "与黑旗营旧部并肩突围"],
                stat_effects=["进入第 5 章：旧盐仓夜审"],
                preview_image_url="/static/theater/scene-tail.jpg",
                child_node_ids=["node_ch5_salt_depot"],
            ),
        ],
    )

    node_ch4_teahouse_duel = StoryBranchNode(
        node_id="node_ch4_teahouse_duel",
        parent_id="node_ch3_gate",
        chapter_number=4,
        title="醉墨楼截暗线",
        chapter_subtitle="第四章 · 狭路交锋线",
        branch_label="长篇主线 · 茶楼截杀",
        choice_id="ch4_gate_teahouse",
        choice_title="醉墨楼截暗线 · 破门硬撼暗青锦幕僚",
        variant_index=1,
        text=ch4_teahouse_duel_text,
        summary="沈照破窗杀入醉墨楼听雨阁，与城守司钱幕僚短刃激战，虽被其借铁蒺藜遁走，却削落半块刻有‘南盐仓甲字库’的青玉私印。",
        ambience_preset="dawn_tension",
        status="completed",
        trust_status="pass",
        quality_summary="干脆利落的狭小空间动作戏，直接咬住幕后主谋钱幕僚与旧盐仓线索。",
        blind_summary="长篇主线第 4 章 · 解锁「城守私印残片与盐仓令」",
        source_run_id=source_run_id,
        relationships=[
            StoryRelationshipState(character_name="苏晚", role_tag="顾家客卿", trust=2, tension=7, mood="危在旦夕", note="钱幕僚受惊后必加速转移人证"),
            StoryRelationshipState(character_name="顾行舟", role_tag="青石城旧友", trust=3, tension=6, mood="并肩作战", note="带商行护院堵死后巷，已与你绑在同一条船上"),
            StoryRelationshipState(character_name="青石城局势", role_tag="图穷匕见", trust=1, tension=9, mood="正面决战", note="钱幕僚身份暴露，城南旧盐仓成为风暴眼"),
        ],
        clues=[clue_button, clue_jade, clue_letter, clue_army_seal, clue_magistrate_seal],
        consequence_notices=[
            "❖ 缴获关键信物：城守私印残片（南盐仓甲字库）",
            "❖ 钱幕僚逃窜 · 城南旧盐仓与顾家船坞全面告急！",
        ],
        media=_media("/static/theater/scene-gate-confront.jpg"),
        choices=[
            StoryChoiceOption(
                id="ch5_from_tea_salt",
                title="直捣城南旧盐仓 · 截获黑旗营旧部与名录",
                tone_tag="暗线溯源",
                hook_excerpt="凭私印刻字直扑甲字库，在火箭落地前见到黑线捕头裴烈与十年血册！",
                character_focus=["沈照", "苏晚", "顾行舟"],
                consequences=["揭开沈顾两家十年旧誓", "获取《黑旗营旧名录》"],
                stat_effects=["进入第 5 章：旧盐仓夜审"],
                preview_image_url="/static/theater/scene-tail.jpg",
                child_node_ids=["node_ch5_salt_depot"],
            ),
            StoryChoiceOption(
                id="ch5_from_tea_siege",
                title="奔袭顾家大船坞 · 截住连夜出逃的楼船",
                tone_tag="巅峰决战",
                hook_excerpt="钱幕僚逃走后必奔水路！提前赶往顾家船坞，一刀斩断楼船出港退路！",
                character_focus=["沈照", "苏晚", "顾行舟"],
                consequences=["火光决战生擒周厉", "双玉合璧开启地宫"],
                stat_effects=["进入第 5 章高潮：血战顾家船坞"],
                preview_image_url="/static/theater/scene-ferry.jpg",
                child_node_ids=["node_ch5_ferry_siege"],
            ),
        ],
    )

    # =========================================================================
    # Classic Chapter 4 Nodes (4 original endpoints; True & Good can continue!)
    # =========================================================================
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
        text=ch4_true_end_text,
        summary="凭荒茶寮偷听来的青火暗号与暗云纹铁证，沈照联手顾行舟与苏晚设局擒获船行大管事周厉，两半黑玉终在破晓渡口合璧。",
        ambience_preset="dawn_tension",
        status="completed",
        trust_status="pass",
        quality_summary="真结局终章：回收前文黑玉、铜扣、火光颜色与船行暗线全部伏笔，且可继续启封城隍庙地宫。",
        blind_summary="TRUE END · 全伏笔回收示范终章",
        source_run_id=source_run_id,
        relationships=[
            StoryRelationshipState(character_name="苏晚", role_tag="并肩同行", trust=5, tension=2, mood="生死之交", note="亲手斩断险局，彻底放下顾家束缚"),
            StoryRelationshipState(character_name="顾行舟", role_tag="重拾信任", trust=4, tension=2, mood="冰释前嫌", note="清除了船行内鬼，与你并立破晓江岸"),
            StoryRelationshipState(character_name="青石城局势", role_tag="破晓清算", trust=3, tension=2, mood="雨过天晴", note="第三股势力落网，密诏新篇开启"),
        ],
        clues=[clue_button, clue_jade, clue_letter, clue_green_fire],
        consequence_notices=[
            "❖ 达成隐藏真结局：TRUE END · 01 青石破晓",
            "❖ 关键物证「两半黑玉」已合璧！可继续前往第 5 章启封地宫！",
        ],
        ending=StoryEndingInfo(
            ending_code="TRUE END · 01",
            title="青石破晓 · 顾命合璧",
            tier="true",
            epilogue="雨停雾散，两半黑玉重归完整。你没有被笑脸迷惑，也没有在疑忌中孤立无援——若想亲手打开密诏真相，还可继续踏入第五章「城隍庙地宫」。",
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
        choices=[
            StoryChoiceOption(
                id="ch5_from_true_vault",
                title="✦ 续篇启封 · 携合璧黑玉踏入城隍庙地宫",
                tone_tag="后日谈主线",
                hook_excerpt="双玉内侧浮现暗纹——趁黎明前踏入城隍庙地宫，亲手读完祖父留下的最后一封信！",
                character_focus=["沈照", "苏晚", "顾行舟"],
                consequences=["开启第 5 章：城隍庙地宫", "解锁第 6 章终极双结局"],
                preview_image_url="/static/theater/scene-true-dawn.jpg",
                child_node_ids=["node_ch5_imperial_vault"],
            ),
        ],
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
        text=ch4_good_end_text,
        summary="沈照与苏晚水路纵火破伏，负伤夺回沈家半块黑玉及船行调货单，成功活出南渡口；凭调货单还可继续杀向顾家船坞。",
        ambience_preset="river_fog",
        status="completed",
        trust_status="pass",
        quality_summary="留有长篇续写余韵的良好结局，苏晚羁绊大幅提升，可直连第 5 章船坞决战。",
        blind_summary="GOOD END · 可继续向第 5 章深入顾家船坞",
        source_run_id=source_run_id,
        relationships=[
            StoryRelationshipState(character_name="苏晚", role_tag="生死搭档", trust=4, tension=3, mood="高度信任", note="与你水路并肩杀出重围"),
            StoryRelationshipState(character_name="顾行舟", role_tag="扑朔迷离", trust=1, tension=6, mood="疑云未散", note="调货单指向顾家船坞，真相尚待深挖"),
            StoryRelationshipState(character_name="青石城局势", role_tag="暗潮延续", trust=0, tension=6, mood="余波未平", note="半块黑玉归位，暗敌退守船坞"),
        ],
        clues=[clue_button, clue_jade, clue_letter, clue_roster],
        consequence_notices=[
            "❖ 达成里程碑结局：GOOD END · 02 江雾孤舟",
            "❖ 新路径开放：可循船行调货单继续追击至第 5 章！",
        ],
        ending=StoryEndingInfo(
            ending_code="GOOD END · 02",
            title="江雾孤舟 · 半玉归位",
            tier="good",
            epilogue="你护住了苏晚，也夺回了沈家那半块黑玉。若不甘心放跑幕后黑手，可循着掌心这张船坞调货单，继续杀入第五章「血战顾家船坞」。",
            unlock_summary="水路破局全员生还，并开启后续第 5–6 章长篇追击线。",
        ),
        media=_media("/static/theater/scene-ferry.jpg"),
        choices=[
            StoryChoiceOption(
                id="ch5_from_good_siege",
                title="乘胜追击 · 循调货单夜袭顾家船坞",
                tone_tag="长篇续战",
                hook_excerpt="不让蒙面头目和幕后黑手跑出青石江口——立刻与苏晚杀向顾家船坞截船！",
                character_focus=["沈照", "苏晚", "顾行舟"],
                consequences=["正面截杀周厉楼船", "开启第 5–6 章终局"],
                preview_image_url="/static/theater/scene-ferry.jpg",
                child_node_ids=["node_ch5_ferry_siege"],
            ),
        ],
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
        text=ch4_normal_end_text,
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
            "❖ 达成结局：NORMAL END · 03 灰烬残玉",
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
        text=ch4_bad_end_text,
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
            "❖ 达成结局：BAD END · 04 红灯沉江（可随时 S/L 回溯改命）",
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

    # =========================================================================
    # Chapter 5 Climax Nodes (3 brand-new chapters)
    # =========================================================================
    node_ch5_ferry_siege = StoryBranchNode(
        node_id="node_ch5_ferry_siege",
        parent_id="node_ch4_gu_mansion",
        chapter_number=5,
        title="血战顾家船坞",
        chapter_subtitle="第五章 · 船坞决战",
        branch_label="高潮主线 · 水陆合围",
        choice_id="ch5_from_mansion_siege",
        choice_title="截杀顾家船坞 · 携密账当众掀翻周厉楼船",
        variant_index=1,
        text=ch5_ferry_siege_text,
        summary="沈照斩断船坞闸索堵死外逃楼船，与苏晚、顾行舟及倒戈捕头裴烈联手生擒周厉与钱幕僚，终在乌木匣中令双半黑玉合璧，显出城隍庙地宫暗纹。",
        ambience_preset="river_fog",
        status="completed",
        trust_status="pass",
        quality_summary="全篇最高燃动作高潮章：水陆合围、旧部反戈、双玉合璧一气呵成。",
        blind_summary="第 5 章大高潮 · 双半黑玉终合璧",
        source_run_id=source_run_id,
        relationships=[
            StoryRelationshipState(character_name="苏晚", role_tag="生死之交", trust=5, tension=3, mood="酣战克敌", note="破水登船斩断退路，亲手制伏周厉"),
            StoryRelationshipState(character_name="顾行舟", role_tag="铁血盟友", trust=5, tension=2, mood="清门立信", note="率府兵合围船坞，彻底洗清顾家嫌疑"),
            StoryRelationshipState(character_name="青石城局势", role_tag="尘埃渐定", trust=3, tension=4, mood="黑手伏诛", note="周厉与钱幕僚落网，城隍庙地宫暗纹已现"),
        ],
        clues=[clue_button, clue_jade, clue_letter, clue_roster, clue_grain_ledger],
        consequence_notices=[
            "❖ 船坞大捷：周厉与钱幕僚当场伏诛！",
            "❖ 两半黑玉严丝合缝 · 城隍庙地宫入口已现形！",
        ],
        media=_media("/static/theater/scene-ferry.jpg"),
        choices=[
            StoryChoiceOption(
                id="ch6_to_vault_from_siege",
                title="黎明前启封地宫 · 亲启先帝密诏与祖父遗书",
                tone_tag="终章前夜",
                hook_excerpt="双玉金纹指向城北城隍庙。三人趁破晓前踏入石阶，直面十年前最深的秘密。",
                character_focus=["沈照", "苏晚", "顾行舟"],
                consequences=["进入城隍庙地宫", "决定青石城与江湖的最终归宿"],
                stat_effects=["解锁核心真相：先帝密诏与家书"],
                preview_image_url="/static/theater/scene-true-dawn.jpg",
                child_node_ids=["node_ch5_imperial_vault"],
            ),
            StoryChoiceOption(
                id="ch5_to_salt_after_siege",
                title="先赴旧盐仓汇合裴烈 · 收回《黑旗营旧名录》",
                tone_tag="补齐铁证",
                hook_excerpt="在开地宫之前，先去城南旧盐仓与裴烈会合，把三百英烈的名录亲手接回来。",
                character_focus=["沈照", "苏晚", "顾行舟"],
                consequences=["补齐《黑旗营旧名录》", "完整回收全部北境伏笔"],
                preview_image_url="/static/theater/scene-tail.jpg",
                child_node_ids=["node_ch5_salt_depot"],
            ),
        ],
    )

    node_ch5_salt_depot = StoryBranchNode(
        node_id="node_ch5_salt_depot",
        parent_id="node_ch4_teahouse_duel",
        chapter_number=5,
        title="旧盐仓夜审",
        chapter_subtitle="第五章 · 黑旗血册",
        branch_label="高潮主线 · 十年冤案",
        choice_id="ch5_from_tea_salt",
        choice_title="直捣城南旧盐仓 · 截获黑旗营旧部与名录",
        variant_index=1,
        text=ch5_salt_depot_text,
        summary="城南旧盐仓中，黑线捕头裴烈亮出黑旗营百户旧身份，交出《三百旧部名录》并揭穿沈、顾两家分藏双玉的十年秘辛；钱幕僚纵火封仓，众人杀出血路直奔城隍庙。",
        ambience_preset="teahouse_ember",
        status="completed",
        trust_status="pass",
        quality_summary="情感最厚重的真相揭示章，串联苏晚兄长、黑旗营与两家先辈全部身世。",
        blind_summary="第 5 章真相核心 · 获得《黑旗营旧名录》",
        source_run_id=source_run_id,
        relationships=[
            StoryRelationshipState(character_name="苏晚", role_tag="同仇敌忾", trust=5, tension=4, mood="旧恨终明", note="终于得知兄长与黑旗营三百弟兄蒙冤真相"),
            StoryRelationshipState(character_name="顾行舟", role_tag="并肩世交", trust=4, tension=3, mood="重续旧誓", note="两家父辈过命交情水落石出"),
            StoryRelationshipState(character_name="青石城局势", role_tag="火海突围", trust=2, tension=8, mood="决战黎明", note="裴烈率旧部断后，你已携名录突围直奔城隍庙"),
        ],
        clues=[clue_button, clue_jade, clue_letter, clue_army_seal, clue_magistrate_seal, clue_black_banner_roll],
        consequence_notices=[
            "❖ 核心真相入手：《黑旗营旧名录》（三百冤魂铁证）",
            "❖ 裴烈率旧部断后 · 全员直奔城隍庙地宫！",
        ],
        media=_media("/static/theater/scene-tail.jpg"),
        choices=[
            StoryChoiceOption(
                id="ch5_to_vault_from_salt",
                title="直奔城隍庙地宫 · 合璧双玉启封先帝密诏",
                tone_tag="终章前夜",
                hook_excerpt="名录在怀，双玉已齐！在黎明到来前推开城隍庙地宫石门，做下最后抉择。",
                character_focus=["沈照", "苏晚", "顾行舟"],
                consequences=["开启城隍庙地宫", "进入第 6 章双重大结局"],
                preview_image_url="/static/theater/scene-true-dawn.jpg",
                child_node_ids=["node_ch5_imperial_vault"],
            ),
        ],
    )

    node_ch5_imperial_vault = StoryBranchNode(
        node_id="node_ch5_imperial_vault",
        parent_id="node_ch5_ferry_siege",
        chapter_number=5,
        title="城隍庙地宫",
        chapter_subtitle="第五章 · 密诏与遗书",
        branch_label="终极分岔 · 命运抉择",
        choice_id="ch6_to_vault_from_siege",
        choice_title="黎明前启封地宫 · 亲启先帝密诏与祖父遗书",
        variant_index=1,
        text=ch5_imperial_vault_text,
        summary="城隍庙正殿密室中，双玉开启紫檀诏匣，沈照读到祖父临终留下的抉择家书：当众呈诏昭雪天下，或焚诏避祸、与苏晚快意江湖？",
        ambience_preset="dawn_tension",
        status="completed",
        trust_status="pass",
        quality_summary="极具文学分量的终极道德抉择章，为全书第六章双结局推上情绪顶峰。",
        blind_summary="第 5 章终极抉择点 · 决定第 6 章最终结局",
        source_run_id=source_run_id,
        relationships=[
            StoryRelationshipState(character_name="苏晚", role_tag="生死相托", trust=5, tension=2, mood="静待抉择", note="无论朝堂昭雪还是江湖远行，皆愿与你同行"),
            StoryRelationshipState(character_name="顾行舟", role_tag="一生挚友", trust=5, tension=2, mood="全力托底", note="愿以顾家基业替你兜底，尊重你最后的决定"),
            StoryRelationshipState(character_name="青石城局势", role_tag="破晓将至", trust=4, tension=3, mood="雨歇天明", note="巡按御史官船辰时靠岸，全城静待终章"),
        ],
        clues=[clue_button, clue_jade, clue_letter, clue_grain_ledger, clue_black_banner_roll],
        consequence_notices=[
            "❖ 亲启祖父遗书与先帝密诏！",
            "❖ 最终命运抉择：决定《雨夜追魂》第 6 章终极结局",
        ],
        media=_media("/static/theater/scene-true-dawn.jpg"),
        choices=[
            StoryChoiceOption(
                id="ch6_grand_truth_choice",
                title="✦ 携密诏登巡按官船 · 当众昭雪黑旗营十年沉冤",
                tone_tag="终极真结局",
                hook_excerpt="不畏京城权贵反扑！辰时码头当众开匣验诏，让三百英魂在朝阳下重见青天！",
                character_focus=["沈照", "苏晚", "顾行舟"],
                consequences=["肃清漕运与北境巨蠹", "解锁 TRUE END · 05 沧澜重明"],
                stat_effects=["全员大团圆 · 终极真结局"],
                is_secret=True,
                preview_image_url="/static/theater/scene-true-dawn.jpg",
                child_node_ids=["node_ch6_grand_truth"],
            ),
            StoryChoiceOption(
                id="ch6_lone_blade_choice",
                title="焚毁密诏抄本 · 只留罪账与苏晚趁晨雾北行江湖",
                tone_tag="江湖结局",
                hook_excerpt="看透朝堂深水，用实账清算青石城毒蛇即可；剩余旧债，由自己与苏晚提刃去江湖讨还！",
                character_focus=["沈照", "苏晚", "顾行舟"],
                consequences=["保两家平安避开朝堂倾轧", "解锁 GOOD END · 06 孤灯北行"],
                stat_effects=["苏晚羁绊拉满 · 侠客双行结局"],
                preview_image_url="/static/theater/scene-ferry.jpg",
                child_node_ids=["node_ch6_lone_blade"],
            ),
        ],
    )

    # =========================================================================
    # Chapter 6 Grand Finales
    # =========================================================================
    node_ch6_grand_truth = StoryBranchNode(
        node_id="node_ch6_grand_truth",
        parent_id="node_ch5_imperial_vault",
        chapter_number=6,
        title="沧澜重明",
        chapter_subtitle="第六章 · GRAND TRUE ENDING · 青天昭雪",
        branch_label="✦ 终极真结局",
        choice_id="ch6_grand_truth_choice",
        choice_title="携密诏登巡按官船 · 当众昭雪黑旗营十年沉冤",
        variant_index=1,
        text=ch6_grand_truth_text,
        summary="辰时青石码头，沈照当众呈上先帝密诏与黑旗营血册，一举掀翻北境巨蠹与漕运毒蛇。秋高气爽时旧铺重开，沈照、苏晚、顾行舟三人再约开春新程。",
        ambience_preset="dawn_tension",
        status="completed",
        trust_status="pass",
        quality_summary="全书 6 章终极圆满真结局：人物弧光完整收束，文风克制隽永。",
        blind_summary="GRAND TRUE END · 05 · 全伏笔终极收束",
        source_run_id=source_run_id,
        relationships=[
            StoryRelationshipState(character_name="苏晚", role_tag="并肩知己", trust=5, tension=0, mood="云开月明", note="亲手为兄长立碑，邀你开春共赴北境新程"),
            StoryRelationshipState(character_name="顾行舟", role_tag="莫逆之交", trust=5, tension=0, mood="春风得意", note="重整顾家航线，提酒常来旧铺对酌"),
            StoryRelationshipState(character_name="青石城局势", role_tag="沧澜重明", trust=5, tension=0, mood="国泰民安", note="十年沉冤昭雪，英烈碑长立青石江岸"),
        ],
        clues=[clue_button, clue_jade, clue_letter, clue_grain_ledger, clue_black_banner_roll],
        consequence_notices=[
            "❖ 达成终极真结局：TRUE END · 05 沧澜重明",
            "❖ 全部 6 章核心伏笔已圆满收束！",
        ],
        ending=StoryEndingInfo(
            ending_code="TRUE END · 05",
            title="沧澜重明 · 青天昭雪",
            tier="true",
            epilogue="从雨夜义庄的一盏孤灯，到朝阳码头的一匣密诏，你守住了公道，也守住了身边愿意把后背交给你的人。雨夜终尽，沧澜重明。",
            unlock_summary="历经六章抽丝剥茧，集齐密诏与名录当众昭雪十年沉冤，达成全篇终极真结局。",
        ),
        media=_media("/static/theater/scene-true-dawn.jpg"),
        choices=[],
    )

    node_ch6_lone_blade = StoryBranchNode(
        node_id="node_ch6_lone_blade",
        parent_id="node_ch5_imperial_vault",
        chapter_number=6,
        title="孤灯北行",
        chapter_subtitle="第六章 · WUXIA ENDING · 江湖夜雨",
        branch_label="★ 隐秘江湖结局",
        choice_id="ch6_lone_blade_choice",
        choice_title="焚毁密诏抄本 · 只留罪账与苏晚趁晨雾北行江湖",
        variant_index=1,
        text=ch6_lone_blade_text,
        summary="沈照亲手焚毁易引灭门之祸的密诏抄本，以实账肃清青石城毒蛇后把善后托付顾行舟，自己携风灯与苏晚并肩北出古城，快意江湖。",
        ambience_preset="river_fog",
        status="completed",
        trust_status="pass",
        quality_summary="潇洒克制的古典武侠收尾：不恋庙堂、双刃入江湖，余韵悠长。",
        blind_summary="WUXIA GOOD END · 06 · 侠客双行结局",
        source_run_id=source_run_id,
        relationships=[
            StoryRelationshipState(character_name="苏晚", role_tag="江湖同行", trust=5, tension=1, mood="笑傲长路", note="一青一墨两道身影并肩北行，再无顾忌"),
            StoryRelationshipState(character_name="顾行舟", role_tag="留城故人", trust=5, tension=1, mood="遥寄顺风", note="留守青石城清扫余波，永留一艘顺风船"),
            StoryRelationshipState(character_name="青石城局势", role_tag="余波平息", trust=4, tension=1, mood="雾散城开", note="贪墨毒蛇伏法，江湖新篇在城门外展开"),
        ],
        clues=[clue_button, clue_jade, clue_letter, clue_grain_ledger, clue_black_banner_roll],
        consequence_notices=[
            "❖ 达成隐秘江湖结局：GOOD END · 06 孤灯北行",
            "❖ 提示：可随时回溯第 5 章地宫体验另一种终极结局！",
        ],
        ending=StoryEndingInfo(
            ending_code="GOOD END · 06",
            title="孤灯北行 · 双刃江湖",
            tier="good",
            epilogue="世间未必处处有青天，但你手里还有一盏灯，身边还有一把同行的刃。青石城的雨停了，而属于你们的万里江湖，才刚刚开始。",
            unlock_summary="以实账清城、焚诏避祸，与苏晚携手纵马江湖，达成隐秘武侠终章。",
        ),
        media=_media("/static/theater/scene-ferry.jpg"),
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
            "node_ch4_gu_mansion": node_ch4_gu_mansion,
            "node_ch4_reed_ambush": node_ch4_reed_ambush,
            "node_ch4_teahouse_duel": node_ch4_teahouse_duel,
            "node_ch4_true_end": node_true_end,
            "node_ch4_warehouse_ally": node_good_end,
            "node_ch4_gu_betrayal": node_normal_end,
            "node_ch4_tragic_trap": node_bad_end,
            "node_ch5_ferry_siege": node_ch5_ferry_siege,
            "node_ch5_salt_depot": node_ch5_salt_depot,
            "node_ch5_imperial_vault": node_ch5_imperial_vault,
            "node_ch6_grand_truth": node_ch6_grand_truth,
            "node_ch6_lone_blade": node_ch6_lone_blade,
        },
    )
