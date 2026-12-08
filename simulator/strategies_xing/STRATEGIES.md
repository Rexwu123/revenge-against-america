# 黎波里打法清单（Xing 路线，35 种）

生成方式：天翼 Xing4.1-Preview（免费 token，2027-01-04 到期），5 次调用、每批 7 种，`--effort none --max-output-tokens 30000`；随后人工修复 8 处生成缺陷并逐项验证。
验证：35/35 通过 `py_compile`；假 state（T1 开局，全部未置灰）调用 `choose()` 均返回合法 id；全置灰状态均正确返回 fallback 行动；首选被禁时均退到未被禁行动；actions 缺失时不崩溃。
其中 chart_ignore.py 按设计永不打暗礁图，newbie_random.py 按设计在 chart 条件满足时 50% 概率打，其余 33 种在岸防>=3 且线索>=2 且未用过且军队<100 时 chart=True。

| 文件名 | 流派 | 一句话思路 | 适用局面 |
|---|---|---|---|
| `arms_rush.py` | 军火商速攻流 | 外交优先arms（+army+diplo双加），内政tax+levy供钱，军事drill叠加，快速把军队冲到70+再转保民心。 | 前期需要快速提升军队和外交的激进局面，适合抢在T17炮击前堆高军队。 |
| `army_surge.py` | 军队冲刺流 | 军队冲刺；军事drill+fort交替把军队冲到80+，内政tax供钱，外交arms补军队；民心只用smallrelief维持在25以上。 | 需要快速堆军队应对军事压力的局面 |
| `audit_stockpile.py` | 审计囤积稳健流 | 内政audit为主攒钱，军事stock为主稳军队民心双加，外交neighbors；全程不选最贵行动（fort/relief/ottoman只在资源充裕且缺口大时用）。 | 稳健保守局面，适合不想冒险、稳步积累资源的玩家。 |
| `balanced_rotation.py` | 均衡轮换流 | 每类行动轮着用，用回合数取模轮换，但跳过会让任一项跌破安全线的轮换项，顺延到下一个。 | 各项指标较均衡、不希望某项过低的风险局面。 |
| `chart_ignore.py` | 暗礁图无视流 | chart永远False，完全不为暗礁图修岸防，资源全投drill/relief/ottoman冲四项合计 | 判断暗礁图收益不值得投入、想纯冲四项合计分数的局面 |
| `chart_must.py` | 暗礁图必打流 | 一切为暗礁图服务，T8前堆coast到3，线索>=2且coast>=3立即chart | 追求暗礁图军队+2收益、愿意为岸防投入资源的局面 |
| `coast_guard_economy.py` | 岸防经济流 | 岸防与经济并重；coast<3时fort，coast>=3后内政audit/tax攒钱、军事fleet赚钱效用，外交ottoman；民心<40才赈济。 | 需要兼顾岸防与财政的稳定局面，适合开局与中期 |
| `conservative_fort.py` | 保守流 | 优先存钱保民心，金钱紧张时只选赚钱内政，民心过低才赈济，军事选便宜保值项，岸防到3即停，外交只用neighbors维持。 | 稳健经营、确保不触发失败线的保守局面。 |
| `diplo_abandon.py` | 外交放弃流 | 外交全程只用最便宜的probe试探议价，省下的钱全投军事drill/fort和内政tax循环。 | 外交分已够用、想集中资源堆金钱和军队的局面。 |
| `diplomat_max.py` | 外交流 | 外交拉满，优先ottoman其次neighbors；内政用levy/tax赚钱供外交；军事只用最便宜的stock保底。 | 外交优势明显、以外交手段化解冲突的局面。 |
| `early_push_late_turtle.py` | 前期猛后期苟流 | T<=10激进（fort+drill+ottoman，tax供钱），T>=11转保守（audit/smallrelief/stock/neighbors，只保不跌破安全线）。 | 前期资源充足想快速拉开差距、后期转为防守保底的情形。 |
| `event_sensitive.py` | 事件敏感流 | 根据回合数动态调整，T17前必堆coast到3，T5前保民心，T17后转贪心冲分 | 熟悉事件节奏、想精确应对各回合事件惩罚的局面 |
| `fort_only.py` | 只修炮台流 | 军事每回合死磕fort直到岸防满5，内政tax+levy供钱保民心，外交neighbors稳外交 | 想要稳扎稳打堆岸防硬抗T17炮击的局面 |
| `fort_specialist.py` | 岸防专精流 | 尽早修满岸防，军事前5回合无条件fort直到coast>=5，内政tax+levy供钱，民心<30才赈济一次；外交ottoman补diplo。 | 专注岸防建设、赌T17炮击事件翻盘的局面。 |
| `gambler_allin.py` | 赌徒流 | 前期all-in岸防赌暗礁图和炮击，前6回合军事必选fort直到岸防>=4，内政tax+levy供钱，民心掉到30也不赈济。 | 高风险高回报、赌固定事件和暗礁图翻盘的局面。 |
| `greedy_ratio.py` | 速通优化流 | 每回合按“合计分/金钱成本”贪心选最高性价比，避开会让任一项低于安全线的选择，避不开时选最不坏的。 | 追求合计分最大化、速通结算的局面。 |
| `late_push_early_turtle.py` | 后期猛前期苟流 | T<=10保守攒钱保民心（audit/smallrelief/stock/probe），T>=11把攒的钱猛花在fort/drill/ottoman/relief上冲分。 | 前期资源紧张需要稳扎稳打、后期有积蓄想全力冲刺的情形。 |
| `levy_neighbors_cycle.py` | 捐输-邻邦循环流 | 内政levy与外交neighbors联动循环（levy加diplo、neighbors加people，形成正反馈）；军事stock/fleet保底。 | 需要同时提升外交和民心的局面，levy和neighbors交替使用形成正反馈循环。 |
| `low_money_survivor.py` | 极限省钱求生流 | 极限省钱；每回合三类都选本类最便宜的未被禁行动（内政audit/levy优先，军事stock，外交probe），只在某项低于安全线（people<25/army<15/diplo<10）时才花一次钱补那项。 | 资源极度紧张、必须精打细算的局面 |
| `military_abandon.py` | 军事放弃流 | 军事只用stock囤积火药粮草；内政tax+relief保钱保民心，外交ottoman+neighbors拉满，靠外交和民心冲结算分。 | 外交和民心已有基础、想放弃军事投入换取高外交分的局面。 |
| `money_hoarder.py` | 金钱囤积流 | 审计+捐输攒钱流，内政轮换audit/levy，tax只在T<=7用；钱不到60不花大钱，军事只用stock/drill，外交只用probe/neighbors。 | 需要快速积累金钱、避免大额开支的局面。 |
| `money_people_seesaw.py` | 金钱民心跷跷板流 | 金钱与民心跷跷板；money高（>=50）就花钱赈济换民心，money低（<30）就tax/levy赚钱，民心高（>=70）就tax，民心低（<45）就relief；军事stock为主。 | 金钱与民心波动交替的局面，适合弹性调控 |
| `never_fort.py` | 从不修炮台流 | 军事永不选fort，drill/fleet/stock轮换堆军队民心，提前对冲T17炮击惩罚 | 愿意接受T17惩罚但靠高军队高民心硬扛的局面 |
| `newbie_random.py` | 新手乱点流 | 每回合随机选未被禁行动，但像真人：前期内政70%概率选tax、军事60%概率选drill；后期随机均匀；chart条件满足时50%概率打。 | 模拟新手随机操作、用于对照基准。 |
| `ottoman_fleet.py` | 奥斯曼舰队联动流 | 外交ottoman+军事fleet联动（diplo与people/army齐涨），内政levy供钱；coast到3即停，不多修。 | 需要外交和军事同步提升的局面，利用ottoman和fleet的双加效果联动发展。 |
| `people_diplo_balance.py` | 民心外交平衡流 | 民心与外交双保；内政看民心（<60 relief，否则 levy），外交看diplo（<30 ottoman，否则 neighbors），军事drill/stock轮换，任一项低于安全线时优先补那项。 | 民心与外交容易同时下滑的局面，适合防守型节奏 |
| `people_edge.py` | 民心崩盘边缘流 | 故意把民心压到20出头换军队；民心>30时内政只选tax/levy，军事drill/fort猛堆军队；民心<=30才用smallrelief救到35左右；外交neighbors补民心。 | 需要快速堆军队、不怕民心危险的激进局面。 |
| `people_first.py` | 民心优先流 | 赈济为主，民心<70就选relief，50-70选smallrelief，民心>=70才考虑tax；军事优先fleet/stock（加民心），外交优先neighbors。 | 民心脆弱、需要以赈济稳民心的局面。 |
| `probe_fearful.py` | 谈崩恐惧流 | 一次不用probe，外交在ottoman/neighbors/arms间按diplo缺口选，内政levy补diplo | 担心probe谈崩扣钱、想稳扎稳打补外交的局面 |
| `probe_fearless.py` | 谈崩不怕流 | 外交每回合必点probe试探议价，省下的钱投fort+drill堆军，内政tax供钱 | 对probe谈崩风险无感、想靠频繁试探快速涨外交的局面 |
| `relief_drill.py` | 赈济操练双保流 | 内政relief/smallrelief保民心、军事drill保军队，两项硬指标优先；外交只用最便宜的probe/neighbors维持diplo不跌破20。 | 民心和军队两项硬指标偏低需要紧急保底的中后期局面。 |
| `tax_fort_sprint.py` | 关税炮台冲刺流 | T<=7靠高税率tax（9金）疯狂攒钱并连修fort到coast>=4，T>=8转relief+ottoman补民心外交；T17炮击靠高岸防硬吃奖励。 | 前期关税税率高时攒钱修炮台，为T17炮击事件做准备的高风险高回报局面。 |
| `tax_relief_cycle.py` | 关税-赈济循环流 | tax一回合、赈济一回合交替循环，用关税赚的钱立刻赈济换民心；军事drill为主，外交neighbors。 | 常规稳扎稳打局面，关税税率高时（前几回合）攒钱，中后期赈济保民心。 |
| `triple_balance.py` | 三维均衡守线流 | 三维均衡守线；每回合先算 money/people/army/diplo 四项，优先补最低的那一项对应的行动，其次补第二低的；四项都>=40时选性价比最高的行动；全程不让任一项低于25。 | 追求四项均衡、不让任何指标崩盘的全能型局面 |
| `turn_aware_pacer.py` | 回合节奏流 | 按回合分段配速；T1-5打基础（tax+drill+neighbors），T6-12补短板（看哪项最低补哪项），T13-17冲岸防与外交（fort+ottoman），T18-20收尾保线（只选不让任一项跌破20的行动）。 | 需要分阶段调整策略的长局，适合有节奏感的玩家 |

注：`newbie_random.py` 的假 state 选择是随机的（前期偏爱 tax/drill），每次运行结果不同。
