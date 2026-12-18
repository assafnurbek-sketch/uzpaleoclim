"""Authored query and passage pairs. No publication text or private data."""
LANGS = ("uz_latn", "uz_cyrl", "ru", "en")
# Each column pairs a query with an independently phrased document in the same language.
ROWS = """
shahriston|шаҳристон|шахристан|shahristan
Shahristonda bozor bo‘lgan.|Шаҳристонда бозор бўлган.|Рынок находился внутри шахристана.|The market stood in the shakhristan.
rabod|рабод|рабад|rabad
Rabodda ustaxonalar bor edi.|Рабодда устахоналар бор эди.|Мастерские располагались в рабаде.|Craftsmen worked in the rabad beyond the walls.
ark|арк|цитадель|citadel
Arkda hukmdor yashagan.|Аркда ҳукмдор яшаган.|Резиденцию нашли в цитадели.|The ruler lived inside the citadel.
uzum urug‘lari|узум уруғлари|виноградные косточки|grape seeds
Uzum danaklari chuqurdan chiqdi.|Узум данаклари чуқурдан чиқди.|В яме найдены косточки винограда.|The pit yielded grape pips.
bug'doy|буғдой|пшеница|wheat
Bug‘doy doni omborda saqlangan.|Буғдой дони омборда сақланган.|В амбаре хранились зерна пшеницы.|The granary contained wheat grains.
arpa|арпа|ячмень|barley
Arpa doni kuygan.|Арпа дони куйган.|Среди злаков обнаружены зерна ячменя.|Charred barley was recovered from ash.
gul changi|гул чанги|пыльца|pollen
Gul changi cho‘kmada saqlangan.|Гул чанги чўкмада сақланган.|В осадке сохранились пыльцевые зерна.|Sediment preserved pollen grains.
fitolitlar|фитолитлар|фитолиты|phytoliths
Fitolit o‘simlikda hosil bo‘ladi.|Фитолит ўсимликда ҳосил бўлади.|В растительной ткани образуются фитолиты.|Silica bodies called phytoliths survive decay.
sopol idishlar|сопол идишлар|керамические сосуды|ceramic vessels
Sopol idish ichida don bor edi.|Сопол идиш ичида дон бор эди.|В керамическом сосуде нашли зерно.|A ceramic vessel held grain.
sopol pishirish xumdoni|сопол пишириш хумдони|гончарная печь|pottery kiln
Xumdonda idishlar pishirilgan.|Хумдонда идишлар пиширилган.|В гончарной печи обжигали посуду.|Pots were fired in a kiln.
sug‘orish kanali|суғориш канали|оросительный канал|irrigation canal
Dalaga ariq orqali suv kelgan.|Далага ариқ орқали сув келган.|Вода поступала на поля по оросительному каналу.|A canal carried water to the fields.
mudofaa devori|мудофаа девори|оборонительная стена|defensive wall
Shaharni qalin devor himoya qilgan.|Шаҳарни қалин девор ҳимоя қилган.|Город окружала крепостная стена.|A rampart protected the town.
radiokarbon sanalash|радиокарбон саналаш|радиоуглеродное датирование|radiocarbon dating
Ko‘mir yoshi uglerod-14 bilan aniqlandi.|Кўмир ёши углерод-14 билан аниқланди.|Возраст угля определили по содержанию углерода-14.|Carbon-14 was used to date charcoal.
dendroxronologiya|дендрохронология|дендрохронология|dendrochronology
Yog‘och yoshi yillik halqalar orqali aniqlandi.|Ёғоч ёши йиллик ҳалқалар орқали аниқланди.|Древесину датировали по годичным кольцам.|Tree rings established the age of the timber.
madaniy qatlam|маданий қатлам|культурный слой|cultural layer
Madaniy qatlamda sopol bor.|Маданий қатламда сопол бор.|В культурном слое выявлены черепки.|Potsherds occurred in the occupation layer.
tandir|тандир|тандыр|tandoor
Tandirda non yopilgan.|Тандирда нон ёпилган.|Хлеб выпекали в тандыре.|Bread was baked in a clay tandoor.
""".strip().splitlines()
QUERIES = [line.split("|") for line in ROWS[::2]]
DOCS = [line.split("|") for line in ROWS[1::2]]
