"""Bind the illustrated edition to built-in chapters without replacing user media."""

from pathlib import Path

from core.models.story_tree import CharacterVisualAnchor, StoryBranchNode, StoryNodeMedia, StoryTree, StoryVisualBeat

_THEATER = Path(__file__).resolve().parents[1] / "webapp" / "static" / "theater"
_PREFIX = "/static/theater/"

_PORTRAITS = {
    "秋纹": ("qiuwen", "怡红院里二十岁的汉族侍女，俏丽的方圆脸，黑亮圆眼，嘴角微扬，一侧脸颊有浅酒窝。发髻挽成两枚扁环，琥珀短簪，藕棕色斜襟比甲配杏白长袖，正托起一角翠蓝雀金裘对灯验针"),
    "文杏": ("wenxing", "蘅芜苑里十八岁的汉族小侍女，短圆脸，微垂的眉梢和细密的短碎发，鼻梁上有淡淡雀斑，怯生生仰头，像刚要鼓起勇气开口。杏黄色绦带束双髻，豆绿布袄上缀一粒杏花结，怀抱一双小布鞋"),
    "田嫂子": ("tian-sao", "四十来岁荣府值夜仆妇，结实圆润的脸庞，眼角饱经风霜，眼神机灵警觉。乌发带几缕银丝，乌木扁簪盘低髻，赭黄夹袄外罩烟蓝粗布背心，悄悄将一盏小风灯藏近腰侧，灯光烘暖下颌"),
    "王嬷嬷": ("wang-momo", "五十多岁的老乳母，瘦长脸，颧骨突出，眼窝微陷，神色忧虑又坚毅。灰白发髻包深靛色素布头巾，枣褐色棉褂，肩上沾一点细雨，双手护住一颗白色围棋子，冷暖分明的黎明光色"),
    "彩屏": ("caiping", "暖香坞里爱顽笑的十八岁汉族侍女，尖巧的下巴，眼尾微翘，笑时露出两颗小虎牙。两条细辫在耳畔盘作圆髻，浅绯色丝绦，淡青灰薄绫长袖罩粉橘色短褙子，手里举起一张剪出小小窗影的白纸"),
    "入画": ("ruhua", "在外做针线活的十九岁旧日侍女，清瘦菱形脸，眼睑略有倦色，注视窗外欲言又止。乌发偏梳后髻，一根竹簪，旧青莲色棉衫配灰白布领，怀中护着半成的镂花纸灯罩，窗下有纤细缝线"),
    "玉钏": ("yuchuan", "王夫人跟前二十岁汉族侍女，秀长鹅蛋脸，眉梢略挑，倔强沉静，眼中微有泪光。黑发梳成平整的侧环髻，鬓角垂两粒玉珠，水青色窄袖长衫，左手腕一只细素银镯，掌心托着一颗褐色念珠"),
    "何婆子": ("he-po", "五十五岁的后门值夜婆子，方阔高颧骨，眉心有深纹，警觉地偏头听门外车声。灰黑头发绾在颈后，用褐色窄抹额收紧，厚实深灰蓝棉袄袖口磨白，提一串老铜门钥匙，身后门缝透入五更薄雾"),
    "周小幺": ("zhou-xiaoyao", "二十多岁的年轻汉族车夫，日晒黝黑的瘦脸，浓眉，唇边初生短髭，倔强又有几分窘迫。乌发束在一顶翻起半边的旧灰毡笠里，穿土黄粗麻短褐和墨蓝布坎肩，握一条稀稀疏疏穿着几枚方孔铜钱的麻绳"),
    "琥珀": ("hupo", "贾母身边二十一岁爱逗人笑的侍女，饱满圆脸，明净杏眼，浅浅抿嘴像正忍笑。盘髻上斜插一支透明琥珀发簪，蜜棕绸缎背心配月白绢衫，指尖轻轻捏着青瓷盏盖钮，灯光与墙上影子相映"),
    "金文翔": ("jin-wenxiang", "三十五岁左右荣府家仆，汉族成年男子，窄额，瘦削颊骨，短八字胡，唇角绷紧，试探地斜睨。头束藏青小布帽，穿褐紫色素缎窄袖长衫，右手将一张无字折契收入左袖，光线横过眉峰"),
    "素云": ("suyun", "稻香村中二十八岁的稳重侍女，面容清淡，细直的眉，略微低垂的眼尾，神情若有所思。素银小簪固定靠后的圆髻，雾蓝色棉绸夹衫，白色素领，提着带一支细竹签的竹编针线篮，秋日柔光"),
    "茜雪": ("qianxue", "二十余岁的故园旧侍女，如今已经自立，脸颊有些清瘦，双眉秀挺，目光从容克制，几丝鬓发拢在耳边。朴素木钗挽起椎髻，灰绯色旧衣罩茶褐布围裙，端着一只豁了小口的白瓷茶钟，茶汤微温"),
    "芳官": ("fangguan", "梨香院出身的十八岁汉族女伶，英气而灵动，宽眉，眼睛乌亮，浅酒窝，一副不服输的神情。额前齐短发，后面短辫束成利落小髻，石榴红短袄外罩柳绿色窄边比甲，手执一对檀木拍板，素颜未上戏妆"),
    "癞头和尚": ("laitou-heshang", "六十余岁云游的汉族老僧，头顶剃净留极短不齐发茬，宽额，长眉，颌下稀疏花白短须，耳垂肥厚，目光澄亮带一丝会心笑意。披土黄与旧棕拼接的百衲袈裟，手持木杖，背后晨雾缭绕"),
    "老艄公": ("lao-shaogong", "年近七旬的中国江边渡船老人，皮肤黝黑粗粝，皱纹细密，眉毛雪白，花白络腮短须，微眯眼凝望对岸。灰发包粗蓝布巾，烟褐色蓑衣覆在靛青棉褂上，手扶磨亮木桨，身后古渡薄雪和枯芦"),
    "周婆子": ("zhou-po", "四十八岁的园中巡夜仆妇，矮胖圆脸，脸颊红润，薄眉和微抬的鼻尖，嘴角藏着笑意，一副忍不住要打听的模样。乌灰小发髻缠墨绿布条，穿褪色松石绿夹袄，袖前捏着一只压扁的金黄鹅油卷"),
    "宝蟾": ("baochan", "二十出头的薛家侍女，乌亮长眉，微斜的凤眼，饱满下唇，面带揶揄，头微微偏向一边。乌发梳成丰润偏髻，缀艳红绒花，绛紫色缎子掐牙背心配浅金色衣袖，手里把玩两朵红色绢海棠"),
    "侯婆子": ("hou-po", "五十来岁卖绒花的市井汉族妇人，额角晒斑，尖下巴，眼角多纹，眉头微皱，脸上带着被人说中心事的羞赧。半白头发裹在靛灰印花头巾里，土红棉布袄，臂弯挎着盛放白兰和海棠绒花的小竹篮"),
    "白老媳妇": ("bai-laoxifu", "玉钏的母亲，五十上下的汉族家仆妇人，颊侧有浅疤，脸庞削瘦，眉眼间积着愁思，抬眼时流露疼惜。灰发低低笼在深褐素布网巾里，洗得泛白的蓝灰长袄配布围腰，双手捧着一碗热面和半枚荷包蛋"),
    "林之孝": ("lin-zhixiao", "五十余岁荣国府男管家，端正长方脸，深眼窝，两鬓泛霜，修整齐整的灰黑胡须，目光内敛审慎。深青色六合帽，墨绿色长衫配深褐色马褂，怀里抱一本深蓝色素面旧账册，手指夹一根算筹"),
    "小吉祥儿": ("xiao-jixiang", "贾母屋里约十岁的天真汉族小女孩，肉嘟嘟的圆脸，圆亮眼睛，鼻头一点墨迹，笑得顽皮。乌发梳两只小丫髻，结浅红绸带，湖蓝色厚棉长袖小袄，衣领齐整，双手握着一支蘸墨的小毛笔，温暖生活肖像"),
    "周太太": ("zhou-taitai", "年近六旬的汉族女塾东家，面颊丰润，眉弯眼慈，银丝与黑发相间，笑容和蔼，神态明达。圆髻配素玉簪，深藕色暗花绸袍外罩黛青色窄边褙子，轻扶一只粗瓷粥碗，身后洁净书塾，天光和暖"),
    "慧忍": ("huiren", "六十来岁的汉族老尼，落发，剃净的头顶，脸型瘦长，额纹细密，眼神慈和而有决断，嘴角微有笑意。穿补过肩头的浅灰褐色宽袖僧衣，朴素木念珠绕腕，手持一盏小铜油灯，庵堂漏雨窗影"),
    "碧月": ("biyue", "李纨身边二十多岁的侍女，弯弯月牙眼，轮廓柔和，腮边浅笑，谈起旧事时眼神温柔。乌发用一根浅竹色发带绕成低髻，发髻旁别一朵细瓣白菊，缥绿色绸衫配米白色背心，胸前捧一面背向镜头的暗铜小镜"),
    "小红": ("xiaohong", "林红玉，与贾芸相伴的二十多岁汉族年轻妇人，瓜子脸，清秀明朗的一双眼睛，眉尾略向上挑，笑意爽利机敏。黑发以一支红漆木簪绾起，砖红色窄袖布衫外罩浅茶色背心，手中几枝青翠菖蒲，身后巷口斜阳"),
    "史湘云": ("xiangyun", "笑靥明朗，绛红衣衫，发髻系红穗，胸前金麒麟"),
    "贾元春": ("yuanchun", "宫中成熟女子，端方的鹅蛋脸，丹唇，眼中疲惫不舍，发间金凤点翠，深朱色金线织锦披帛，背景高墙宫灯"),
    "贾惜春": ("xichun", "年轻闺秀，纤细清冷，瘦削尖下巴，小巧低髻竹簪，雾灰青色素衣，握一枝带墨的细竹画笔，庵院竹影"),
    "妙玉": ("miaoyu", "带发修行的年轻成年女尼，乌发挽成道髻，神色清高孤绝，素净雪青灰海青衣，捧着小小青瓷茶碗，窗外一枝红梅"),
    "贾巧姐": ("qiaojie", "清秀朴实的七岁小女孩，明亮圆眼，亲切笑容，乌发双丫髻，鹅黄色夹棉袄长袖衣领整齐，捧一个五彩小纸风车，背后有乡村老槐树，温暖安然的家庭肖像"),
    "李纨": ("liwan", "三十岁寡居女主人，气质娴静淡泊，略圆长脸，微微蹙眉，深靛蓝白边上衣，老银簪绾住乌发，怀抱书卷，稻香村木窗外秋收"),
    "秦可卿": ("keqing", "太虚幻境中浮现的端丽成年女子，细眉，目光含愁，藕粉色交领绣折枝暗花衣衫，云鬓海棠花钿，雾中红纱帘，庄重入梦"),
    "紫鹃": ("zijuan", "细长眼睛的成年年轻女侍，温和坚定，紫丁香色布衫，乌发偏髻，一根朴素紫绸发带，手拿素白手绢，潇湘馆竹窗"),
    "平儿": ("pinger", "温柔机敏的成年年轻侍女，明亮柔和双眼，松青色斜襟衣衫，头发梳得整齐，银簪与淡水珠，手持铜钥匙圈，背后是烛光账房"),
    "贾母": ("jiamu", "七十余岁的贵族老祖母，神态慈爱却不乏威严，丰润银发发髻缀翡翠和珍珠，暗葡萄紫色织锦褂，手扶红木拐杖，金色寿堂帷幔虚化"),
    "贾政": ("jiazheng", "五十多岁的中国文官父亲，脸型方正，留半长的花白胡须，黑色中式古代软巾冠帽，庄重沉郁，半垂眼眸，深蓝织纹圆领袍，书斋，案上笔架"),
    "刘姥姥": ("liulaolao", "六十多岁中国北方乡村老妪，饱经风霜深皱纹，笑得亲切爽朗，灰发裹深蓝头巾，打补丁的靛青粗布棉袄，怀抱一篮枣子，黄昏农舍"),
    "花袭人": ("xiren", "精干沉静的成年年轻侍女，细长鹅蛋脸，秋香色衣衫，素净挽髻上有两枝小桂花，手中一件折叠的衣裳，暖色内室"),
    "麝月": ("sheyue", "活泼中带着怅惘的成年年轻侍女，圆脸，齐刘海，成对小银饰，双环髻，月蓝色衣裙和暗青镶边，捏着一小卷金线，暖灯照着左颊"),
    "莺儿": ("ying_er", "明丽的年轻成年侍女，笑意盈盈，金黄褙子，双鬟低髻，嫩黄花饰，手中一缕彩绦盘成精致如意结，薛家窗下"),
    "香菱": ("xiangling", "素雅柔弱的年轻成年女子，细弯眉，眉心一点小如米粒的胭脂痣，苍白面颊，杏仁色淡绣菱花长袖，怀中诗稿，窗外枯荷"),
    "晴雯": ("qingwen", "眉眼飞扬的年轻成年侍女，骄傲倔强，浓淡相宜的眉毛，桃红里衣外罩青莲色刺绣比甲，乌发间一支银簪，手捧孔雀蓝金线绣缎，夜色中暖灯"),
    "薛姨妈": ("xueyi", "五十来岁丰润慈和主母，细眉含笑，石青色缎面折枝纹比甲外罩墨紫短袄，簪银扁方，手里拿一只暖手炉，薛家厅堂"),
    "贾环": ("jiahuan", "十七岁少年公子，细长脸，神色机警而不服气，略显旧的赭色窄袖棉袍，青布束发，指尖沾了墨，冬日冷书房"),
    "青儿": ("qinger", "十三岁乡村小姑娘，梳两条长麻花辫，脸颊晒得泛红，笑眼弯弯，齐整的粗布豆绿长袖夹袄，手里提纸做的小灯，农家庭院"),
    "臻儿": ("zhener", "十八岁倔强女侍，眼睛圆而有神，乌发梳双螺髻，旧杏粉长袖布袄，单手提一只小绒花篮，庄宅后院"),
    "贾兰": ("jialan", "年轻书生，面庞清秀端正，眉目沉稳，头戴传统儒巾，湖蓝色素面交领长衫，腋下夹几本线装书，竹帘下初晴晨光"),
    "金鸳鸯": ("yuanyang", "老祖母身边的得力年轻女侍，鹅蛋脸，鼻梁有很淡的雀斑，眼神果决，鸦青色比甲配素白领口，腕上两个银镯，背景暗红帷幔"),
    "雪雁": ("xueyan", "江南年轻丫鬟，清圆脸白皮肤，双低髻有两根小白绢带，青白色小立领棉衫，抱深红的手炉，窗外烟雨竹叶"),
    "王夫人": ("wangfuren", "五十岁上下的府中夫人，脸庞端正、目光深沉审慎，乌发间微见灰丝，服饰厚重深褐暗绣，手捻檀木佛珠，背后佛龛微光"),
    "赵姨娘": ("zhao", "四十来岁的中年妇人，面容清瘦，低髻微乱，神色欲言又止，不甘与脆弱交织，暗玫瑰色家常褂，鬓边小铜簪，手笼袖口"),
    "侍书": ("shishu", "探春身边能干的成年年轻女侍，偏长脸，干脆的眉眼，梳两缕发辫在脑后编成髻，葱绿镶蓝边短袄，手持木尺，远处江上帆影"),
    "杏儿": ("xinger", "朴实的十岁小女孩，扎红绳小辫，脸蛋圆圆，眉眼俏皮，淡咖啡色整齐高领长袖衣裳，手托裹油纸的小饼，江南小书塾"),
    "蒋玉菡": ("jiangyuhan", "二十余岁俊秀戏曲演员男子卸了戏妆，乌发戴黑色软巾，秀美细长眉，灰白宽袖袍，温柔浅笑，怀抱折叠着的绛紫戏衣，梨园后台"),
    "绣橘": ("xiuju", "忠心又急切的年轻女侍，短圆脸，乌发系豆青发带，橘褐对襟细布长袖袄，抱着卷起的针线包，黑木门边雨丝"),
    "贾琏": ("jialian", "二十多岁贵家公子，清俊而略带倨傲，细长眼，青玉发冠、绀青织金长袍，手拿一柄折扇，账房雕花窗"),
    "贾芸": ("jiayun", "二十多岁的青年男子，高挑，日晒后小麦色皮肤，眉目清朗，青绸包髻，朴素蓝灰色窄袖衣，衣袖挽起，身后园中未开的花木"),
    "茗烟": ("mingyan", "年轻活泼的书童，束发戴小青巾，轻快又心虚的眼神，棕色麻布长袖衣，腰侧带青布书袋，路边茶肆"),
}

# The same person appears in different circumstances in the original and alternate accounts.
_VARIANTS = (
    ("贾母", "jiamu-pose", (81, 85, 89, 90, 91, 94, 95)),
    ("贾政", "jiazheng-pose", (91, 93, 115, 119, 120)),
    ("秦可卿", "keqing-pose", (114, 117, 120)),
    ("李纨", "liwan-pose", (83, 95, 96, 108, 113, 115)),
    ("妙玉", "miaoyu-pose", (107, 114)),
    ("晴雯", "qingwen-pose", (81, 89, 114, 116)),
    ("麝月", "sheyue-thread", (81, 114)),
    ("香菱", "xiangling-pose", (86, 87, 88)),
    ("贾惜春", "xichun-pose", (85, 94, 95)),
    ("贾元春", "yuanchun-pose", (90, 91, 114)),
    ("紫鹃", "zijuan-pose", (82, 89, 101, 102, 103)),
    ("花袭人", "xiren-pose", (81, 82, 89, 110)),
    ("贾宝玉", "baoyu-grief", (95, 96, 102, 103)),
    ("贾宝玉", "baoyu-snow", (116, 117, 118, 119, 120)),
    ("林黛玉", "daiyu-ill", (82, 87, 90, 101, 102)),
    ("薛宝钗", "baochai-wedding", (104,)),
    ("薛宝钗", "baochai-home", range(105, 121)),
    ("王熙凤", "wangxifeng-ill", (98, 99, 106)),
    ("贾探春", "tanchun-sea", (100, 111, 120)),
    ("贾巧姐", "qiaojie-weave", (120,)),
    ("贾惜春", "xichun-nun", (109, 120)),
    ("史湘云", "xiangyun-school", (108, 120)),
)


_OPENING = (
    ("第八十一回", "怡红梦醒", "hl-opening-dawn.webp", ["贾宝玉", "花袭人"]),
    ("次日起来，也不梳洗", "独祭芙蓉", "hl-scene-81.webp", ["贾宝玉"]),
    ("宝玉听说，忙将稿子递给她", "花畔改诔", "hl-opening-manuscript.webp", ["贾宝玉", "林黛玉"]),
    ("且说宝玉从花畔回来", "空院回廊", "hl-opening-corridor.webp", ["贾宝玉", "花袭人"]),
    ("正说着，忽有丫头来传道", "迎春归宁", "hl-opening-return.webp", ["贾迎春", "王夫人"]),
    ("于是迎春略整了妆", "紫菱留子", "hl-opening-chess.webp", ["贾迎春", "贾宝玉"]),
    ("宝玉一路送到园门", "人去洲空", "scene-honglou-ziling.jpg", ["贾宝玉"]),
    ("王夫人闻报", "病中探望", "hl-opening-sickbed.webp", ["贾宝玉", "林黛玉"]),
)


def _opening_vertical(filename: str) -> str:
    if filename == "scene-honglou-ziling.jpg":
        return _PREFIX + "hl-opening-islet-tall.webp"
    return _PREFIX + filename.replace(".webp", "-tall.webp")


def _illustrate_opening(node: StoryBranchNode) -> bool:
    # Only upgrade the bundled two-shot opening, never a director's custom cut.
    if node.media.image_url != _PREFIX + "hl-scene-81.webp" or node.media.video_url or node.media.vertical_image_url:
        return False
    if [b.beat_id for b in node.beats] != ["hl_ch81_b1", "hl_ch81_b2"] or any(
        b.media.source_mode != "builtin_asset" or b.media.video_url or b.media.vertical_image_url for b in node.beats
    ):
        return False
    paragraphs = [p.strip() for p in node.text.splitlines() if p.strip()]
    beats: list[StoryVisualBeat] = []
    for marker, label, filename, cast in _OPENING:
        start = next((i for i, text in enumerate(paragraphs) if text.startswith(marker)), None)
        if start is None or (beats and start <= beats[-1].start_paragraph):
            return False
        if beats:
            beats[-1].end_paragraph = start - 1
        beats.append(
            StoryVisualBeat(
                beat_id=f"hl_ch81_{filename.rsplit('.', 1)[0]}",
                label=label,
                start_paragraph=start,
                end_paragraph=len(paragraphs) - 1,
                focus_characters=cast,
                media=StoryNodeMedia(
                    image_url=_PREFIX + filename,
                    vertical_image_url=_opening_vertical(filename),
                    image_status="ready",
                    source_mode="builtin_asset",
                    image_provider="builtin:imagegen" if filename.endswith(".webp") else "builtin:nano-banana",
                ),
            )
        )
    node.media.image_url = beats[0].media.image_url
    node.media.vertical_image_url = beats[0].media.vertical_image_url
    node.beats = beats
    return True


def apply_honglou_art(tree: StoryTree) -> bool:
    """Upgrade the artwork in saved editions as well as in new trees."""
    assets = {p.name for p in _THEATER.glob("*.webp")}
    changed = False
    anchors = tree.visual_bible.character_anchors
    names = {a.name for a in anchors}
    for name, (slug, description) in _PORTRAITS.items():
        filename = f"portrait-hl-{slug}.webp"
        if name not in names and filename in assets:
            anchors.append(CharacterVisualAnchor(
                name=name, appearance=description, portrait_prompt=f"{name}，{description}",
                portrait_url=_PREFIX + filename,
            ))
            changed = True

    for node in tree.nodes.values():
        key = node.node_id
        if key != "root" and not key.startswith("node_hl_"):
            continue
        ch = node.chapter_number
        suffix = "81" if key == "root" else key.removeprefix("node_hl_").removeprefix("ch")
        filename = "hl-scene-" + suffix.replace("_", "-") + ".webp"
        if filename in assets:
            for media in [node.media, *(b.media for b in node.beats if b.start_paragraph == 0)]:
                if (media.image_url or "").startswith(_PREFIX + "scene-honglou-"):
                    media.image_url = _PREFIX + filename
                    media.image_provider = "builtin:imagegen"
                    changed = True
        if key == "root" and _illustrate_opening(node):
            changed = True
        if key == "root" and len(node.beats) == len(_OPENING):
            for beat, (_, _, image, _) in zip(node.beats, _OPENING):
                if (beat.media.image_url == _PREFIX + image and not beat.media.vertical_image_url
                        and beat.media.source_mode == "builtin_asset" and not beat.media.video_url):
                    beat.media.vertical_image_url = _opening_vertical(image)
                    changed = True
        if not node.media.music_url:
            parting = ch in {84, 85, 88, 90, 91, 95, 96, 97, 98, 99, 100, 101, 102, 103, 106, 107, 109, 116, 118, 119}
            track = "finale" if node.ending else "parting" if parting else "garden"
            node.media.music_url = f"{_PREFIX}hl-music-{track}.mp3"
            changed = True

        variants = {name: slug for name, slug, chapters in _VARIANTS if ch in chapters}
        if key.startswith(("node_hl_tale_", "node_hl_interlude_")):
            if ch == 84:
                variants["贾迎春"] = "yingchun-free"
            if ch == 89 or key in {"node_hl_tale_102_b", "node_hl_tale_102_c"}:
                variants["林黛玉"] = "daiyu-oath"
                variants.pop("贾宝玉", None)
        for name, slug in variants.items():
            filename = f"portrait-hl-{slug}.webp"
            if filename in assets and name not in node.portrait_overrides:
                node.portrait_overrides[name] = _PREFIX + filename
                changed = True

        for ending in [node.ending, *node.ending_variants]:
            if ending and not ending.image_url:
                filename = ending.ending_code.replace("_", "-") + ".webp"
                if filename in assets:
                    ending.image_url = _PREFIX + filename
                    changed = True

    for node in tree.nodes.values():
        for choice in node.choices:
            if not (choice.preview_image_url or "").startswith(_PREFIX + "scene-honglou-"):
                continue
            target = tree.nodes.get(choice.child_node_ids[0]) if choice.child_node_ids else node
            if target and (target.media.image_url or "").startswith(_PREFIX + "hl-scene-"):
                choice.preview_image_url = target.media.image_url
                changed = True
    return changed
