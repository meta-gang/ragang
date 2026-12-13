"""Function words used by ``TextAnalyzer`` to recognize a language and to drop noise.

Each list holds only frequent grammatical words: articles, prepositions, conjunctions, pronouns
and auxiliaries. They decide which language a text is written in, and only the list of that
language is removed from it. A language without a list keeps all of its words.
"""


import unicodedata


def _words(text: str) -> frozenset[str]:
    # The same form as analyzed text, for example for the final sigma in Greek.
    return frozenset(unicodedata.normalize("NFKC", text).casefold().split())


# Kiwi emits verb stems without ``다`` (``하``, ``있``), so both forms are listed.
KOREAN_STOPWORDS = _words("""
것 수 등 및 또는 그리고 그러나 하지만 그래서 그런데 따라서 즉 또 또한 혹은
이 그 저 이것 그것 저것 여기 거기 저기 이런 그런 저런 어떤 무슨 무엇 뭐 뭔가 어느
누구 언제 어디 어떻게 왜 얼마 얼마나 몇
하 하다 있 있다 되 되다 없 없다 같 같다 않 않다 이다 아니 아니다
대하 대하다 위하 위하다 통하 통하다 관하 관하다 의하 의하다
때 경우 중 내 외 간 점 데 바 듯 뿐 따름 정도 관련 대한 위한 통한
좀 잘 더 덜 매우 아주 너무 정말 다 모두 모든 각 여러 우리 저희 너희 당신
알려 주 주다 주세요 알 알다 싶 싶다 말 말다 보 보다
""")

ENGLISH_STOPWORDS = _words("""
a an the and or but if then else when while of at by for with about against between
into through during before after above below to from up down in out on off over under
again further once here there all any both each few more most other some such no nor
not only own same so than too very can will just should now is are was were be been
being have has had having do does did doing i me my myself we our ours ourselves you
your yours yourself yourselves he him his himself she her hers herself it its itself
they them their theirs themselves what which who whom this that these those am
how why where would could may might must shall also as please tell give
""")

# Languages of one script, in the order that decides a tie.
LATIN = {
    "en": ENGLISH_STOPWORDS,
    "de": _words("""der die das den dem des ein eine einen einem einer eines und oder aber ist sind war waren wird
        werden wurde mit von vom zu zum zur im in an am auf für bei nach aus über unter durch als wie was wer wo
        wann welche welcher welches es er sie wir ihr ich sich auch dass wenn kann können muss hat haben"""),
    "fr": _words("""le la les un une des du de et ou mais est sont était être a ont avec pour par sur dans en au aux
        que qui quoi quel quelle quels quelles où quand comment ce cet cette ces il elle ils elles nous vous je se
        sa son ses leur leurs plus comme si"""),
    "es": _words("""el la los las un una unos unas y o pero es son era ser está están de del en con por para al a que
        qué quién cuál cuáles cómo cuándo dónde se su sus lo le les este esta estos estas como más si"""),
    "pt": _words("""o a os as um uma uns umas e ou mas é são era ser está estão de do da dos das em no na nos nas com
        por para ao aos à às que quem qual quais como quando onde se seu sua seus suas este esta isso mais"""),
    "it": _words("""il lo la i gli le un uno una e ed o ma è sono era essere di del della dei delle degli in nel nella
        con per da dal dalla al alla a che chi quale quali come quando dove si suo sua questo questa più"""),
    "nl": _words("""de het een en of maar is zijn was waren wordt worden met van voor naar op in aan bij uit over door
        als wat wie waar wanneer welke hoe dit dat deze die je we ze hij er ook te om"""),
    "sv": _words("""en ett och eller men är var att det den de som på i med för av till från om när hur vad vem vilken
        vilka denna detta har kan ska inte"""),
    "da": _words("""en et og eller men er var at det den de som på i med for af til fra om når hvordan hvad hvem
        hvilken hvilke denne dette har kan skal ikke"""),
    "no": _words("""en et og eller men er var å at det den de som på i med for av til fra om når hvordan hva hvem
        hvilken hvilke denne dette har kan skal ikke"""),
    "fi": _words("ja tai mutta on ovat oli että se ne tämä nämä joka jotka kun miten mikä mitä kuka missä milloin"),
    "pl": _words("""i oraz lub ale jest są był być w we na z ze do od dla po o u przez przy że się to ten ta te jak
        co kto gdzie kiedy który która które jego jej ich"""),
    "cs": _words("""a nebo ale je jsou byl být v ve na z ze do od pro po o u při že se to ten ta jak co kdo kde kdy
        který která které jeho její jejich"""),
    "ro": _words("""și sau dar este sunt era fi în pe cu de la din pentru prin un o unei unui ale al a că se ce cine
        care cum când unde"""),
    "hu": _words("a az és vagy de van vannak volt hogy egy nem ez ezek mi ki hol mikor hogyan mely melyik"),
    "tr": _words("""ve veya ama bir bu şu o ile için de da ki ne kim nerede nasıl hangi mi mı mu mü olan olarak gibi
        kadar"""),
    "id": _words("""dan atau tetapi adalah yang di ke dari untuk dengan pada oleh ini itu apa siapa mana kapan
        bagaimana akan telah juga dalam"""),
    "vi": _words("""và hoặc nhưng là của các những một có được cho với trong trên tại từ đến khi này đó gì ai đâu nào
        như thế thì mà ở bao nhiêu"""),
}
CYRILLIC = {
    "ru": _words("""и или но а в во на с со к ко по из за от до о об для при у не что кто где когда как какой какая
        какие это этот эта эти тот он она они мы вы я его её их быть был была были есть бы же ли"""),
    "uk": _words("""і й або але а в у на з із зі до по за від для при не що хто де коли як який яка які це цей ця ці
        він вона вони ми ви я його її їх бути був була були є б ж чи"""),
    "bg": _words("""и или но а в във на с със към по от за до при не че какво кой къде кога как това този тази тези
        той тя те ние вие аз е са беше да се ще"""),
}
GREEK = {"el": _words("""ο η το οι τα του της των τον την και ή αλλά είναι ήταν σε στο στη στην στον στα στις με για από
    που ποιος ποια τι πως πώς πότε πού ότι να θα ένα μια ένας αυτό αυτός αυτή""")}
ARABIC = {
    "ar": _words("و أو في من إلى على عن مع هذا هذه ذلك تلك التي الذي الذين هو هي هم ما ماذا كيف متى أين كم هل أن إن كان كانت"),
    "fa": _words("و یا در از به با برای که این آن است هست بود را چه چگونه کجا کی می آیا تا هر"),
    "ur": _words("اور یا میں سے کو کا کی کے پر یہ وہ ہے ہیں تھا تھی کیا کیسے کب کہاں کون نے بھی"),
}
HEBREW = {"he": _words("של את על עם אל מן או גם זה זאת זו הוא היא הם הן אני אנחנו מה מי איך מתי איפה כמה כי אם היה היו")}
DEVANAGARI = {
    "hi": _words("और या में से को का की के पर यह वह ये वे है हैं था थी थे क्या कैसे कब कहाँ कौन ने भी कि जो एक"),
    "mr": _words("आणि किंवा मध्ये ला चा ची चे वर हा ही हे तो ती ते आहे आहेत होता काय कसे कधी कुठे कोण ने की जो एक"),
}
WORD_SCRIPTS = {"latin": LATIN, "cyrillic": CYRILLIC, "greek": GREEK, "arabic": ARABIC, "hebrew": HEBREW,
                "devanagari": DEVANAGARI}

# Languages written without spaces. The words come from their segmenters.
CHINESE_STOPWORDS = _words("""
的 了 在 是 和 与 與 及 或 也 就 都 而 但 把 被 对 對 从 從 到 于 於 等 这 這 那 我 你 您 他 她 它 们 們 我们 我們
什么 什麼 怎么 怎麼 如何 哪 哪里 哪裡 谁 誰 吗 嗎 呢 吧 啊 之 其 所 以 为 為 有 会 會 能 可以 请 請 个 個
""")
JAPANESE_STOPWORDS = _words("する いる ある なる れる られる できる 居る 有る 成る 為る 出来る こと もの ため よう それ これ どう いう 言う")
THAI_STOPWORDS = _words("ที่ และ หรือ ใน ของ เป็น มี ได้ ให้ จะ กับ จาก โดย ว่า นี้ นั้น ก็ แต่ ซึ่ง เพื่อ คือ อยู่ แล้ว ไหม อะไร อย่างไร ครับ ค่ะ คะ")
