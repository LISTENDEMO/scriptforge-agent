import { FormEvent, useCallback, useEffect, useMemo, useState } from 'react'
  import type { ReactNode } from 'react'
  import {
    BookOpenText,
    Bot,
    Check,
    CheckCircle2,
    Clapperboard,
    Circle,
    Database,
    FileText,
    Gauge,
    Loader2,
    PenLine,
    Play,
    Plus,
    ScrollText,
    Shuffle,
    Sparkles,
    Trash2,
    TriangleAlert,
    Wand2,
  } from 'lucide-react'
  import { api } from './api'
  import { EpisodeDocument } from './EpisodeDocument'
  import type { StreamEvent } from './api'
import type { AgentResult, CoreRequirements, GenerationStage, ModelName, Operations, ScriptProject } from './types'

  type PageKey = 'requirements' | GenerationStage
  type ExecutionNode = {
    name: string
    role: string
    summary: string
    findings: string[]
    status: 'queued' | 'running' | 'done' | 'warning'
  }

  // 用于保存正在执行的任务状态到 localStorage
  type RunningTaskState = {
    projectId: string
    stage: GenerationStage
    episodeNumber: number
    episodeEnd?: number
    model_name: ModelName
    startedAt: number
    loading: boolean // 保存 loading 状态
    executionNodes: ExecutionNode[] // 保存执行节点状态
  }

  const RUNNING_TASK_KEY = 'scriptforge_running_task'

  // 保存正在执行的任务到 localStorage
  function saveRunningTask(task: RunningTaskState | null) {
    if (task) {
      localStorage.setItem(RUNNING_TASK_KEY, JSON.stringify(task))
    } else {
      localStorage.removeItem(RUNNING_TASK_KEY)
    }
  }

  // 从 localStorage 恢复正在执行的任务
  function loadRunningTask(): RunningTaskState | null {
    const stored = localStorage.getItem(RUNNING_TASK_KEY)
    if (!stored) return null
    try {
      const task = JSON.parse(stored) as RunningTaskState
      // 如果任务超过 30 分钟，认为已过期，清除
      if (Date.now() - task.startedAt > 30 * 60 * 1000) {
        localStorage.removeItem(RUNNING_TASK_KEY)
        return null
      }
      return task
    } catch {
      return null
    }
  }

const initialRequirements: CoreRequirements = {
  audience: '女频',
  script_type: '短剧',
  total_episodes: 60,
  act1_episodes: 10,
  act2_episodes: 30,
  duration_minutes: 1,
  word_count: '450-800字',
  format: '标准格式',
  custom_format: '',
  style: '沙雕搞笑',
  era: '现代',
  theme: '玄幻',
  emotion: '追妻火葬场',
  time_background: '现代都市',
  has_golden_finger: false,
  golden_finger_type: '无',
  title_structure: '情绪事件 + 反差',
  heroine: '呆萌',
  heroine_job: '快穿任务者',
  hero: '阴郁',
  hero_job: '普通学生/高中生/大学生',
  villain: '伪善型',
  core_text: '',
  extra_requirements: '背景：无；其他要求：无；要求结构化输出；RAG 只学习真实案例的爽点、节奏设计、台词密度和钩子方式，禁止照抄。',
  model_name: 'gpt-4.1-mini',
}

const pageMeta: Record<PageKey, { label: string; eyebrow: string; icon: typeof Sparkles; stage?: GenerationStage }> = {
  requirements: { label: '核心要求', eyebrow: 'Brief', icon: Wand2 },
  inspiration: { label: '剧本灵感', eyebrow: 'Concept', icon: Sparkles, stage: 'inspiration' },
  outline: { label: '分集大纲', eyebrow: 'Beat Sheet', icon: ScrollText, stage: 'outline' },
  script: { label: '剧本正文', eyebrow: 'Draft', icon: PenLine, stage: 'script' },
}

const optionSets = {
  audience: ['女频', '男频'],
  scriptType: ['短剧', '漫剧', '动态漫'],
  format: ['标准格式', '自定义格式'],
  customFormats: [], // 用户自定义格式的存储
  styles: ['随机', '总裁文', '穿越文', '纯爱', '虐恋文', '甜宠文', '种田文', '女强文', '宫斗文', '娱乐圈文', '年代文', '无CP', '替身文', '脑洞文', '团宠文', '医妃文', '军恋文', '读心流', '攻略文', '真假千金文', '先婚后爱流', '爽文', '重生文', '宅斗文', '萌宝文', '快穿文', '系统文', '大女主文', '空间文', '马甲文', '女尊文', '西方魔幻文', '东方玄幻文'],
  themes: ['随机', '都市', '言情', '宫斗', '宅斗', '末世', '虐恋', '家庭伦理', '玄幻', '奇幻', '灵异', '二次元', '游戏', '仙侠', '娱乐圈', '职场/官场', '西方玄幻', '百合', '耽美', '科幻', '体育', '军事', '武侠'],
  emotions: ['随机', '追妻火葬场', '优雅打脸', '穿书成反派后自救', '扮猪吃老虎', '重生复仇', '团宠', '修罗场', '金手指', '替身', '生态建设', '空间种植', '商业巨擘', '捉迷藏', '家道中落', '厨艺比拼', '共同劳作', '重建家园', '三角恋', '多角恋', '意外邂逅', '同桌情缘', '校园霸凌', '自我怀疑', '重男轻女', '破解谜团', '考研', '自恋', '校霸', '时尚逆袭', '技能解锁', '契约恋爱', '欢喜冤家', '完美复仇', '先婚后爱', '浪漫约会', '旧情复燃', '打脸虐渣', '争夺孩子', '角色黑化', '亲情回暖', '父母祭天', '自我实现', '重组家庭', '雨中共伞', '冲喜', '偶遇前夫', '财迷', '相亲闹剧', '小三', '打脸反派', '前任比惨', '绿茶', '替嫁', '爱上反派', '伪替身', '真假合作', '双替身', '收购并购', '男二上位', '技术创新', '炮灰翻身', '攻略反派', '反派自救', '拯救反派', '配角上位', '白月光'],
  eras: ['古代', '现代', '未来', '架空'],
  backgrounds: ['随机', '现代都市', '古代架空', '封建王朝', '末日废土', '异世界', '修真世界', '现代校园', '异能都市', '古代宫廷', '修仙界', '核战后的地球', '现代修仙', '青春校园', '现代家庭', '现代豪门', '黑暗时代', '古代穿越', '现代军事战争', '二战战场', '女尊王朝', '魔法世界', '二次元世界', '玄幻大陆', '赛博朋克', '外星文明', '古代中国', '古希腊城邦', '未来深空探险', '平行宇宙', '民国', '古代中东', '东海龙宫', '古代非洲', '伊甸园', '古代欧洲', '未来校园'],
  goldenFinger: ['无', '不劳而获系统', '势力/店铺系统', '职业类系统', '任务类系统', '选择类系统', '幕后系统', '学霸系统', '提示类系统', '推演模拟器', '声望信仰类', '反派类系统', '合成类系统', '复制类系统', '功德类系统', '吞噬类系统', '面板类', '重生信息差', '体质类金手指', '能力类金手指', '特殊类金手指'],
  titleStructures: ['情绪事件 + 反差', '身份标签 + 身份反差/颠覆性行为', '世界观 + 反差 / 高燃目标', '时间标签 + 爽点', '原著IP + 颠覆性脑洞'],
  heroines: ['随机', '呆萌', '傲娇', '高冷', '耽美女主', '灰姑娘', '大小姐', '泼辣', '御姐', '萝莉', '女尊', '吃货', '财迷', '花痴', '古灵精怪', '天才', '直球', '控制狂', '神医', '特工', '学霸', '毒舌', '逗比', '海后', '绿茶', '白莲花', '白月光', '圣母', '家族弃女', '温婉', '废柴', '咸鱼', '摆烂', '自律', '扮猪吃虎', '聪慧', '神秘', '天真', '话痨', '腹黑', '热血', '恋爱脑', '独立', '贤妻良母', '多面人格', '外星人', '女汉子', '开心果', '小恶魔', '文静', '凉薄', '清纯', '妖媚', '小仙女', '佛系', '乖巧', '坚强', '懒癌晚期', '反套路', '女武神', '社交达人', '女强人', '女巫', '系统携带者'],
  heroes: ['随机', '阴郁', '腹黑', '阳光', '骚气', '逗比', '热血', '面瘫', '自闭', '装纯', '谨慎', '潇洒', '暴戾', '校霸', '学霸', '学渣', '斯文败类', '白切黑', '狼狗', '奶狗', '弟弟型', '毒蛇', '残疾', '二代', '帝王', '天才', '恶魔', '铁血', '兵王', '魔尊', '仙帝', '神秘', '懒懒', '冰山', '精英', '游戏高手', '杀手', '狂野不羁', '幽默风趣', '侠客', '才子', '外星人', '沉默寡言', '风流倜傥', '野心家', '公子哥', '少年郎', '谋谋君子', '锦衣卫', '情圣', '忠犬', '话痨', '忍辱负重', '单纯', '小混混', '阴柔', '风流', '沉稳', '心机深', '干练', '多情', '多病', '重情重义', '美食大师', '渣勇', '运筹帷幄', '改革者', '纯真', '偏爱女主', '古有欲强', '病娇', '狼人', '无男主'],
  villains: ['随机', '伪善型', '嫉妒型', '绿茶型', '病娇型', '黑化型', '智谋型', '复仇型', '小三', '恶霸男配', '恶毒继母', '恶毒继父', '竞争对手', '前男友', '前女友', '负心汉', '出轨渣男', '迷糊反派', '权臣', '天灾', '地痞流氓', '异能组织', '校园恶霸', '前世情敌', '邪恶保姆', '家族压力', '家仆内奸', '妖魔鬼怪', '伪君子', '汉奸', '军阀', '特务', '江湖骗子', '门派叛徒', '作孽者', '黑粉', '凶手', '帮凶', '白眼狼', '幕后黑手', '旧情人', '前朝余孽', '妈宝男', '黑道人物', '秘密情人', '笨贼', '自我镜像', '恶毒女配型', '阴险狡诈型', '权力欲望型', '自私自利型', '心理扭曲型', '理念冲突型', '立场对立型', '复杂矛盾型', '反派重生者'],
  heroineJobs: ['快穿任务者', '豪门千金/大小姐', '契约妻子/替身情人', '律师/检察官/法官', '老师/教授/辅导员', '设计师', '学生/高中生/大学生', '演员/歌手/练习生', '经纪人/助理/化妆师', '医生/护士', '作家/编剧', '画家/插画师', '音乐家/作曲家', '舞蹈家/舞者', '美食家/餐饮主理人', '游戏开发者/主播', '秘书/助理', '运动员/教练', '科学家/研究员', '图书馆管理员', '客服人员', '保姆/月嫂/育儿嫂', '心理咨询师', '导游/旅游体验师', '公务员', '银行职员/柜员', 'HR/行政/前台', '茶艺师', '留学生', '配音演员/CV', '手办原型师', '服装设计师', '化妆品研发师', '网红/自媒体博主', '密室逃脱设计师', '文物修复师', '非遗传承人', '律师助理', '女城管', '女社区工作者', '女保镖经纪人', '女私人管家', '女侍酒师'],
  heroJobs: ['普通学生/高中生/大学生', '兵王/特种兵/雇佣兵', '大佬/巨擘重生', '医生/神医', '厨师/小餐馆老板', '程序员/码农', '游戏玩家/职业选手', '孤儿/少小子/打工仔', '保安/小区保安', '司机/网约车司机', '外卖员/快递员', '警察/刑警', '老师/教授', '律师/实习律师', '法医', '科研/研究员', '运动员/教练', '主播/网红/UP主', '异能者', '消防员/救援队员', '包工头/建筑工人', '渔民/海员/船长', '农民', '卡车司机', '漫画家/插画师', '作家/网络作家', '调酒师/咖啡师', '健身教练', '魔术师', '房产中介', '记者/摄影师', '主持人/司仪', '外汇交易员', '程序员鼓励师', '入殓师', '守陵人', '道士/和尚/风水先生', '催收员', '网管', '图书馆管理员', '博物馆保安', '动物园饲养员', '植物学家', '地质学家', '飞行员/机长', '学徒', '反英雄', '克隆人', '天使/堕天使', '精神念师', '地下拳手', '跑酷玩家', '极限运动员', '荒野求生专家', '发明家/民科', '心理医生', '修真者', '战地记者', '无国界医生', '城管', '代驾', '说唱歌手'],
}

const extraEmotionTags = [
  '穿成反派后自救', '穿成人生对照组', '伪女主', '大女主', '爽文逆袭', '闪婚流', '契约到期', '双向暗恋', '高岭之花',
  '理想破灭', '套娃系统', '双废柴', '退婚反噬', '异地恋', '师徒', '跨国婚姻', '占穿今', '恶搞告白', '末穿现',
  '恶搞约会', '强者归来', '恶搞日常', '备胎转黑', '捡漏', '身份乌龙', '双重生', '古早文', '真命天子',
  '破镜重圆', '真命天女', '女扮男装', '预言之子', '青梅竹马', '霸道护短', '真假千金', '回忆杀', '求生欲',
  '相爱相杀', '病情错付', '对抗命运', '召唤', '玄学', '炼器', '事务所', '制作人', '萌宠', '奇遇连连',
  '异兽驯养', '天降竹马', '互换人生', '三生三世', '马甲互怼', '近水楼台', '爱情战争', '转世轮回',
  '杀妻证道', '修炼受挫', '空间灵泉', '悲情英雄', '龙傲天', '电车难题', '玛丽苏', '梦想破灭', '锦鲤',
  '规划未来', '咸鱼', '升级流', '双面间谍', '封神流', '战神流', '逆天改命', '掌心宠', '心尖宠', '小妈文学',
  '自我攻略', '打卡签到', '纸片人', '时尚灾难', '氪金', '吃醋闹剧', 'APP', '正邪相恋', '隐婚', '一念成魔',
]

const extraBackgroundTags = [
  '超脑AI统治的未来地球', '新兰卡的幽灵寺庙', '清神黄昏后的重建时代', '史前恐龙时代与时间旅行者的冲突',
  '神话中的北欧斯加德', '虚拟游戏中的异世界求生', '2050年全球机器人足球赛', '明末清初的抗清斗争',
  '澳大利亚内陆的原民灵地', '古代亚马逊部落世界', '克隆人时代', '未来世界的殖民叛逃人社会',
  '以太界的飘渺仙踪', '古代华夏神话世界', '灵异都市的驱邪除妖', '地下城与武侠的奇幻结合',
  '古老图腾文化中的神秘力量', '骑士精神与魔法并行的世界', '穿梭历史的魔法师', '仙魔大战中的禁忌之恋',
  '马尔代夫的海底幽灵船', '魔法与修真并存的奇幻界', '泰国阿育陀耶王朝', '玛雅文明的神秘修炼',
  '仙侠与妖精的和平共处时代', '二次元融合的东方仙境', '古代希腊的奥林匹克运动会', '幻翅版的古代非洲帝国',
  '日本战国时期的阴阳师修仙', '穿越咸壶适角色', '古代玛雅球赛', '穿越到异界', '韩国古代的九尾狐传说',
  '22世纪全球电子竞技冠军赛', '虚拟现实仙侠体验世界', '星际文明', '星际旅行中的东方神话',
  '古代欧洲', '遥远的外太空殖民地', '玄幻武侠中的灵兽与勇者决斗', '明代海禁下的海盗武侠',
  '南非的神族隔离时期', '科技公司背后的武侠组织', '古代中东', '蒸汽朋克运动会', '东海龙宫',
  '古代非洲', '现代科技公司背后的武侠组织', '未来深空探险', '古代美洲', '穿梭于不同小说世界的旅者',
  '拥有自我意识的智能魔法阵', '00年代互联网创业', '太平盛世的隐藏门派', '西班牙', '90年代怀旧校园',
  '太阳系边缘的冰巨星荒原地', '与妖精共存的奇幻乡村', '80年代复古风', '火星殖民地的独立战争',
  '美洲原住民抵抗战争', '抗日战争时期', '未来城市海底大赛', '魔法学院都市', '北洋政府时期',
  '19世纪欧洲列强争霸时期', '古代宫廷巅峰大赛', '辛亥革命时期', '未来科技驱动的体育比赛',
  '时间扭曲的迷失岛屿', '太平天国运动时期', '一战前的奥斯曼帝国', '康乾盛世时期',
  '古代丝绸之路的商队之旅', '机械与魔法结合的齿轮城市', '明末清初', '赛博朋克城市', '古巴比伦文明',
  '万历三大征时期', '未来战争中的无人作战系统', '现代都市修仙', '时空裂缝小镇', '元末农民起义时期',
  '抗战时期的上海滩', '未来星际足球联赛', '文艺复兴意大利', '宛和下西洋时期', '现代都市的网络生活',
  '唐末农民起义', '现代都市的网络生活', '仙侠版的冰淇淋时代', '安史之乱', '19世纪印度象棋锦标赛',
  '平行时空的唐朝修仙盛世', '唐朝盛世',
]

function uniqueTags(tags: string[]) {
  return Array.from(new Set(tags))
}

optionSets.emotions = uniqueTags([...optionSets.emotions, ...extraEmotionTags])
optionSets.backgrounds = uniqueTags([...optionSets.backgrounds, ...extraBackgroundTags])

function pick<T>(items: T[]) {
  return items[Math.floor(Math.random() * items.length)]
}

function buildCoreSummary(requirements: CoreRequirements) {
  const formatDisplay = requirements.format === '自定义格式' && requirements.custom_format
    ? `自定义格式：${requirements.custom_format}`
    : `剧本格式：${requirements.format}`
  return [
    `${requirements.audience};`,
    `类型：${requirements.script_type};`,
    `集数：${requirements.total_episodes};`,
    `每集时长：${requirements.duration_minutes}分钟;`,
    `一卡集数：${requirements.act1_episodes};`,
    `二卡集数：${requirements.act2_episodes};`,
    `每集字数：${requirements.word_count || '不设定'};`,
    `${formatDisplay};`,
    `文风模式：${requirements.style};`,
    `年代：${requirements.era};`,
    `题材：${requirements.theme};`,
    `情节：${requirements.emotion};`,
    `是否出现金手指：${requirements.has_golden_finger ? '是' : '否'};`,
    `金手指类型：${requirements.has_golden_finger ? requirements.golden_finger_type : '无'};`,
    `标题结构：${requirements.title_structure};`,
    `时空背景：${requirements.time_background};`,
    `女主人设：${requirements.heroine};`,
    `女主身份职业：${requirements.heroine_job || '不设定'};`,
    `男主人设：${requirements.hero || '不设定'};`,
    `男主身份职业：${requirements.hero_job || '不设定'};`,
    `反派人设：${requirements.villain};`,
    requirements.extra_requirements || '其他要求：无;',
  ].join('\n')
}

function withCoreSummary(requirements: CoreRequirements): CoreRequirements {
  return { ...requirements, core_text: buildCoreSummary(requirements) }
}

function requirementsForSubmit(requirements: CoreRequirements, model_name: ModelName): CoreRequirements {
  return {
    ...requirements,
    model_name,
    core_text: requirements.core_text.trim() || buildCoreSummary(requirements),
  }
}

function clampNumber(value: number, min: number, max: number) {
  if (Number.isNaN(value)) return min
  return Math.max(min, Math.min(max, value))
}

function App() {
  const [requirements, setRequirements] = useState<CoreRequirements>(initialRequirements)
  const [operations, setOperations] = useState<Operations | null>(null)
  const [history, setHistory] = useState<ScriptProject[]>([])
  const [project, setProject] = useState<ScriptProject | null>(null)
  const [page, setPage] = useState<PageKey>('requirements')
  const [episodeNumber, setEpisodeNumber] = useState(1)
  const [scriptStart, setScriptStart] = useState(1)
  const [scriptEnd, setScriptEnd] = useState(1)
  const [outlineTarget, setOutlineTarget] = useState(initialRequirements.total_episodes)
  const [selectedModel, setSelectedModel] = useState<ModelName>(initialRequirements.model_name)
  const [episodeDialog, setEpisodeDialog] = useState<GenerationStage | null>(null)
  const [oneClickDialog, setOneClickDialog] = useState(false)
  const [oneClickOutlineTarget, setOneClickOutlineTarget] = useState(initialRequirements.total_episodes)
  const [oneClickScriptTarget, setOneClickScriptTarget] = useState(initialRequirements.total_episodes)
  const [notes, setNotes] = useState('')
  const [reviewNote, setReviewNote] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [executionNodes, setExecutionNodes] = useState<ExecutionNode[]>([])
  const [restoringTask, setRestoringTask] = useState(false) // 是否正在恢复任务

  const loadMeta = useCallback(async () => {
    const ops = await api.operations()
    const projects = ops.model.options?.length ? await api.projects().catch(() => [] as ScriptProject[]) : []
    setOperations(ops)
    setHistory(projects)
  }, [])

  // 恢复正在执行的任务
  const restoreRunningTask = useCallback(async () => {
    const task = loadRunningTask()
    if (!task) return

    setRestoringTask(true)
    console.log('[INFO] 检测到未完成的任务，尝试恢复:', task)

    // 立即恢复 loading 状态和执行节点状态，确保 UI 显示转圈圈
    setLoading(task.loading)
    if (task.executionNodes && task.executionNodes.length > 0) {
      setExecutionNodes(task.executionNodes)
    }

    try {
      // 先获取项目状态
      const currentProject = await api.projects().then(projects =>
        projects.find(p => p.id === task.projectId)
      )

      if (!currentProject) {
        console.log('[WARN] 项目不存在，清除任务状态')
        saveRunningTask(null)
        setRestoringTask(false)
        setLoading(false)
        return
      }

      // 设置项目状态
      setProject(currentProject)
      setRequirements(currentProject.requirements)
      setSelectedModel(task.model_name)
      setPage(task.stage)
      setEpisodeNumber(task.episodeNumber)
      if (task.episodeEnd) {
        setScriptStart(task.episodeNumber)
        setScriptEnd(task.episodeEnd)
      }
      setError('')

      // 重新订阅 SSE 流
      let streamed = ''
      const consume = (event: StreamEvent) => {
        if (event.type === 'agent_plan') {
          const newNodes = event.nodes.map((name, index) => ({
            name,
            role: '',
            summary: '',
            findings: [],
            status: (index === 0 ? 'running' : 'queued') as ExecutionNode['status'],
          }))
          setExecutionNodes(newNodes)
          // 更新 localStorage
          const currentTask = loadRunningTask()
          if (currentTask) {
            saveRunningTask({ ...currentTask, executionNodes: newNodes })
          }
        }
        if (event.type === 'agent_progress') {
          setExecutionNodes((current) => {
            const updated = applyAgentProgress(current, event.agent)
            // 更新 localStorage
            const currentTask = loadRunningTask()
            if (currentTask) {
              saveRunningTask({ ...currentTask, executionNodes: updated })
            }
            return updated
          })
        }
        if (event.type === 'start' || event.type === 'meta') {
          streamed = ''
          setProject(event.project)
        }
        if (event.type === 'episode_done') {
          setProject((current) => {
            if (!current) return current
            return {
              ...current,
              episode_scripts: { ...current.episode_scripts, [String(event.episode)]: event.script },
            }
          })
        }
        if (event.type === 'chunk') {
          streamed += event.content
          setProject((current) => {
            if (!current) return current
            const stage = event.stage
            if (stage === 'script') {
              return { ...current, current_stage: stage, script: streamed }
            }
            return { ...current, current_stage: stage, [stage]: streamed }
          })
        }
        if (event.type === 'done') {
          setProject(event.project)
          setExecutionNodes((current) => current.map((node) => (
            node.status === 'running' ? { ...node, status: 'done' } : node
          )))
          saveRunningTask(null) // 任务完成，清除状态
          setLoading(false)
        }
        if (event.type === 'error') {
          setError(event.detail)
          saveRunningTask(null)
          setLoading(false)
        }
      }

      await api.streamGenerate(task.projectId, {
        stage: task.stage,
        notes: '',
        episode_number: task.episodeNumber,
        episode_start: task.stage === 'script' ? task.episodeNumber : undefined,
        episode_end: task.stage === 'script' ? task.episodeEnd : undefined,
        model_name: task.model_name,
      }, consume)

      // 刷新元数据
      const ops = await api.operations()
      const projects = ops.model.options?.length ? await api.projects().catch(() => [] as ScriptProject[]) : []
      setOperations(ops)
      setHistory(projects)
    } catch (err) {
      console.error('[ERROR] 恢复任务失败:', err)
      setError(err instanceof Error ? err.message : '恢复任务失败')
      saveRunningTask(null)
      setLoading(false)
    } finally {
      setRestoringTask(false)
    }
  }, [])

  useEffect(() => {
    void loadMeta().catch((err) => setError(err instanceof Error ? err.message : '加载失败'))
  }, [loadMeta])

  // 检查是否有正在执行的任务需要恢复
  useEffect(() => {
    const task = loadRunningTask()
    if (task && !restoringTask && !loading) {
      void restoreRunningTask()
    }
  }, [restoreRunningTask, restoringTask, loading])

  const activeStage = pageMeta[page].stage
  const activeOutput = useMemo(() => {
    if (!project || !activeStage) return ''
    if (activeStage === 'script') return project.episode_scripts?.[String(episodeNumber)] || project.script || ''
    return project[activeStage] || ''
  }, [activeStage, episodeNumber, project])

  async function submitRequirements(event?: FormEvent) {
    event?.preventDefault()
    await runStage('inspiration', { createNew: true })
  }

  async function runStage(stage: GenerationStage, options?: { createNew?: boolean; episode?: number; episodeEnd?: number }) {
    setLoading(true)
    setError('')
    setPage(stage)
    try {
      const syncedRequirements = requirementsForSubmit(requirements, selectedModel)
      setRequirements(syncedRequirements)
      const episode = options?.episode ?? (stage === 'outline' ? outlineTarget : episodeNumber)
      const requestedEnd = options?.episodeEnd ?? episode
      const episodeEnd = stage === 'script' ? clampNumber(Math.max(episode, requestedEnd), episode, syncedRequirements.total_episodes) : episode
      const generatePayload = {
        stage,
        notes,
        episode_number: episode,
        episode_start: stage === 'script' ? episode : undefined,
        episode_end: stage === 'script' ? episodeEnd : undefined,
        model_name: selectedModel,
      }
      let streamed = ''
      let outlinePreviewBase = ''
      let createdProjectId = ''

      // 保存任务状态到 localStorage（用于刷新后恢复）
      const saveTaskState = (projectId: string, nodes?: ExecutionNode[]) => {
        saveRunningTask({
          projectId,
          stage,
          episodeNumber: episode,
          episodeEnd: stage === 'script' ? episodeEnd : undefined,
          model_name: selectedModel,
          startedAt: Date.now(),
          loading: true,
          executionNodes: nodes || [],
        })
      }

      const consume = (event: StreamEvent) => {
        if (event.type === 'agent_plan') {
          // 立即初始化执行节点列表，第一个节点为 running
          const initialNodes = event.nodes.map((name, index) => ({
            name,
            role: '',
            summary: '',
            findings: [],
            status: (index === 0 ? 'running' : 'queued') as ExecutionNode['status'],
          }))
          setExecutionNodes(initialNodes)
        }
        if (event.type === 'agent_progress') {
          setExecutionNodes((current) => {
            // 如果节点列表为空，先创建一个包含当前 agent 的列表
            if (current.length === 0) {
              const newNode = {
                name: event.agent.name,
                role: event.agent.role,
                summary: event.agent.summary,
                findings: event.agent.findings,
                status: (event.agent.status === 'needs_review' ? 'warning' : 'done') as ExecutionNode['status'],
              }
              // 更新 localStorage
              const currentTask = loadRunningTask()
              if (currentTask) {
                saveRunningTask({ ...currentTask, executionNodes: [newNode] })
              }
              return [newNode]
            }
            const updated = applyAgentProgress(current, event.agent)
            // 更新 localStorage
            const currentTask = loadRunningTask()
            if (currentTask) {
              saveRunningTask({ ...currentTask, executionNodes: updated })
            }
            return updated
          })
        }
        if (event.type === 'start' || event.type === 'meta') {
          streamed = ''
          outlinePreviewBase = event.stage === 'outline' ? event.project.outline || '' : ''
          setProject(event.project)
          // 保存任务状态（包含当前 executionNodes）
          if (event.project.id) {
            saveTaskState(event.project.id, executionNodes)
          }
        }
        if (event.type === 'episode_done') {
          setProject((current) => {
            if (!current) return current
            return {
              ...current,
              episode_scripts: { ...current.episode_scripts, [String(event.episode)]: event.script },
            }
          })
        }
        if (event.type === 'chunk') {
          streamed += event.content
          setProject((current) => {
            if (!current) return current
            if (event.stage === 'script') {
              if (episodeEnd > episode) {
                return {
                  ...current,
                  current_stage: event.stage,
                  script: streamed,
                }
              }
              return {
                ...current,
                current_stage: event.stage,
                script: streamed,
                episode_scripts: { ...current.episode_scripts, [String(episode)]: streamed },
              }
            }
            if (event.stage === 'outline' && event.mode === 'live' && outlinePreviewBase.trim()) {
              return {
                ...current,
                current_stage: event.stage,
                outline: `${outlinePreviewBase.trim()}\n\n${streamed.trimStart()}`,
              }
            }
            return { ...current, current_stage: event.stage, [event.stage]: streamed }
          })
        }
        if (event.type === 'done') {
          createdProjectId = event.project.id
          setProject(event.project)
          setExecutionNodes((current) => current.map((node) => (
            node.status === 'running' ? { ...node, status: 'done' } : node
          )))
          // 任务完成，清除 localStorage 中的任务状态
          saveRunningTask(null)
        }
        if (event.type === 'error') {
          // 任务出错，清除任务状态
          saveRunningTask(null)
        }
      }
      if (!project || options?.createNew) {
        await api.streamProject(syncedRequirements, consume)
        if (stage !== 'inspiration' && createdProjectId) {
          streamed = ''
          // 保存新的任务状态
          saveTaskState(createdProjectId)
          await api.streamGenerate(createdProjectId, generatePayload, consume)
        }
      } else {
        // 保存任务状态
        saveTaskState(project.id)
        await api.streamGenerate(project.id, generatePayload, consume)
      }
      await loadMeta()
    } catch (err) {
      setError(err instanceof Error ? err.message : '生成失败')
      // 任务失败，清除任务状态
      saveRunningTask(null)
    } finally {
      setLoading(false)
    }
  }

  // 一键生成：依次生成灵感、大纲、正文
  async function runOneClick(outlineEpisodes: number, scriptEpisodes: number) {
    setLoading(true)
    setError('')
    setOneClickDialog(false)
    try {
      const syncedRequirements = requirementsForSubmit(requirements, selectedModel)
      setRequirements(syncedRequirements)
      let projectId = ''
      let streamed = ''
      let outlinePreviewBase = ''

      // 步骤1：生成灵感
      setPage('inspiration')
      const consumeInspiration = (event: StreamEvent) => {
        if (event.type === 'agent_plan') {
          const initialNodes = event.nodes.map((name, index) => ({
            name,
            role: '',
            summary: '',
            findings: [],
            status: (index === 0 ? 'running' : 'queued') as ExecutionNode['status'],
          }))
          setExecutionNodes(initialNodes)
        }
        if (event.type === 'agent_progress') {
          setExecutionNodes((current) => {
            if (current.length === 0) {
              return [{
                name: event.agent.name,
                role: event.agent.role,
                summary: event.agent.summary,
                findings: event.agent.findings,
                status: (event.agent.status === 'needs_review' ? 'warning' : 'done') as ExecutionNode['status'],
              }]
            }
            return applyAgentProgress(current, event.agent)
          })
        }
        if (event.type === 'start' || event.type === 'meta') {
          streamed = ''
          setProject(event.project)
          if (event.project.id) {
            // 保存任务状态
            saveRunningTask({
              projectId: event.project.id,
              stage: 'inspiration',
              episodeNumber: outlineEpisodes,
              episodeEnd: scriptEpisodes,
              model_name: selectedModel,
              startedAt: Date.now(),
              loading: true,
              executionNodes: [],
            })
          }
        }
        if (event.type === 'chunk') {
          streamed += event.content
          setProject((current) => current ? { ...current, inspiration: streamed } : null)
        }
        if (event.type === 'done') {
          projectId = event.project.id
          setProject(event.project)
          setExecutionNodes((current) => current.map((node) => (
            node.status === 'running' ? { ...node, status: 'done' } : node
          )))
          // 保存任务状态
          saveRunningTask({
            projectId: event.project.id,
            stage: 'inspiration',
            episodeNumber: outlineEpisodes,
            episodeEnd: scriptEpisodes,
            model_name: selectedModel,
            startedAt: Date.now(),
            loading: true,
            executionNodes: [],
          })
        }
      }
      await api.streamProject(syncedRequirements, consumeInspiration)
      if (!projectId) throw new Error('灵感生成失败，无法获取项目ID')

      // 步骤2：生成大纲
      streamed = ''
      setPage('outline')
      // 更新任务状态
      saveRunningTask({
        projectId,
        stage: 'outline',
        episodeNumber: outlineEpisodes,
        episodeEnd: scriptEpisodes,
        model_name: selectedModel,
        startedAt: Date.now(),
        loading: true,
        executionNodes: [],
      })
      const consumeOutline = (event: StreamEvent) => {
        if (event.type === 'agent_plan') {
          const initialNodes = event.nodes.map((name, index) => ({
            name,
            role: '',
            summary: '',
            findings: [],
            status: (index === 0 ? 'running' : 'queued') as ExecutionNode['status'],
          }))
          setExecutionNodes(initialNodes)
        }
        if (event.type === 'agent_progress') {
          setExecutionNodes((current) => {
            if (current.length === 0) {
              return [{
                name: event.agent.name,
                role: event.agent.role,
                summary: event.agent.summary,
                findings: event.agent.findings,
                status: (event.agent.status === 'needs_review' ? 'warning' : 'done') as ExecutionNode['status'],
              }]
            }
            return applyAgentProgress(current, event.agent)
          })
        }
        if (event.type === 'start' || event.type === 'meta') {
          streamed = ''
          outlinePreviewBase = event.project.outline || ''
          setProject(event.project)
        }
        if (event.type === 'chunk') {
          streamed += event.content
          setProject((current) => {
            if (!current) return null
            if (event.mode === 'live' && outlinePreviewBase.trim()) {
              return { ...current, outline: `${outlinePreviewBase.trim()}\n\n${streamed.trimStart()}` }
            }
            return { ...current, outline: streamed }
          })
        }
        if (event.type === 'done') {
          setProject(event.project)
          setExecutionNodes((current) => current.map((node) => (
            node.status === 'running' ? { ...node, status: 'done' } : node
          )))
        }
      }
      await api.streamGenerate(projectId, {
        stage: 'outline',
        notes: '',
        episode_number: outlineEpisodes,
        model_name: selectedModel,
      }, consumeOutline)

      // 步骤3：生成剧本正文
      streamed = ''
      setPage('script')
      setEpisodeNumber(1)
      setScriptStart(1)
      setScriptEnd(scriptEpisodes)
      // 更新任务状态
      saveRunningTask({
        projectId,
        stage: 'script',
        episodeNumber: 1,
        episodeEnd: scriptEpisodes,
        model_name: selectedModel,
        startedAt: Date.now(),
        loading: true,
        executionNodes: [],
      })
      const consumeScript = (event: StreamEvent) => {
        if (event.type === 'agent_plan') {
          const initialNodes = event.nodes.map((name, index) => ({
            name,
            role: '',
            summary: '',
            findings: [],
            status: (index === 0 ? 'running' : 'queued') as ExecutionNode['status'],
          }))
          setExecutionNodes(initialNodes)
        }
        if (event.type === 'agent_progress') {
          setExecutionNodes((current) => {
            if (current.length === 0) {
              return [{
                name: event.agent.name,
                role: event.agent.role,
                summary: event.agent.summary,
                findings: event.agent.findings,
                status: (event.agent.status === 'needs_review' ? 'warning' : 'done') as ExecutionNode['status'],
              }]
            }
            return applyAgentProgress(current, event.agent)
          })
        }
        if (event.type === 'start' || event.type === 'meta') {
          streamed = ''
          setProject(event.project)
        }
        if (event.type === 'episode_done') {
          setProject((current) => {
            if (!current) return null
            return { ...current, episode_scripts: { ...current.episode_scripts, [String(event.episode)]: event.script } }
          })
        }
        if (event.type === 'chunk') {
          streamed += event.content
          setProject((current) => {
            if (!current) return null
            if (scriptEpisodes > 1) {
              return { ...current, script: streamed }
            }
            return { ...current, script: streamed, episode_scripts: { ...current.episode_scripts, ['1']: streamed } }
          })
        }
        if (event.type === 'done') {
          setProject(event.project)
          setExecutionNodes((current) => current.map((node) => (
            node.status === 'running' ? { ...node, status: 'done' } : node
          )))
          // 任务完成，清除状态
          saveRunningTask(null)
        }
      }
      await api.streamGenerate(projectId, {
        stage: 'script',
        notes: '',
        episode_number: 1,
        episode_start: 1,
        episode_end: scriptEpisodes,
        model_name: selectedModel,
      }, consumeScript)

      await loadMeta()
    } catch (err) {
      setError(err instanceof Error ? err.message : '一键生成失败')
      // 任务失败，清除状态
      saveRunningTask(null)
    } finally {
      setLoading(false)
    }
  }

  // 继续生成大纲：从当前已生成的集数继续
  async function continueOutline() {
    if (!project) return
    const currentUntil = project.outline_until_episode || 0
    const target = Math.min(currentUntil + 20, requirements.total_episodes)
    setOutlineTarget(target)
    await runStage('outline', { episode: target })
  }

  // 继续生成剧本正文：从最后一个已生成的集数继续
  async function continueScript() {
    if (!project) return
    const generatedEpisodes = Object.keys(project.episode_scripts ?? {}).map(Number).sort((a, b) => a - b)
    const lastEpisode = generatedEpisodes.length > 0 ? Math.max(...generatedEpisodes) : 0
    const start = lastEpisode + 1
    const end = Math.min(start + 5, requirements.total_episodes)
    setScriptStart(start)
    setScriptEnd(end)
    await runStage('script', { episode: start, episodeEnd: end })
  }

  async function review(decision: 'approve' | 'revise' | 'return') {
    if (!project) return
    setLoading(true)
    setError('')
    try {
      setProject(await api.review(project.id, { decision, reviewer: '主编', note: reviewNote }))
    } catch (err) {
      setError(err instanceof Error ? err.message : '审核失败')
    } finally {
      setLoading(false)
    }
  }

  function resetProject() {
    setProject(null)
    setPage('requirements')
    setNotes('')
    setReviewNote('')
    setEpisodeNumber(1)
    setScriptStart(1)
    setScriptEnd(1)
    setOutlineTarget(requirements.total_episodes)
    setEpisodeDialog(null)
  }

  async function removeProject(id: string) {
    setLoading(true)
    setError('')
    try {
      await api.deleteProject(id)
      if (project?.id === id) resetProject()
      await loadMeta()
    } catch (err) {
      setError(err instanceof Error ? err.message : '删除失败')
    } finally {
      setLoading(false)
    }
  }

  function loadProject(item: ScriptProject) {
    setProject(item)
    setRequirements(item.requirements)
    setSelectedModel(item.model_name)
    setOutlineTarget(item.outline_until_episode || item.requirements.total_episodes)
    const generated = Object.keys(item.episode_scripts ?? {}).map(Number).sort((a, b) => b - a)
    setEpisodeNumber(generated[0] || 1)
    setScriptStart(generated[0] || 1)
    setScriptEnd(generated[0] || 1)
    setPage(item.current_stage)
  }

  return (
    <main className="app-shell">
      <header className="topbar">
        <button className="brand-mark" type="button" onClick={() => setPage('requirements')}>
          <Clapperboard size={20} />
          <span>ScriptForge</span>
        </button>
        <div className="project-title">
          <span>Writers' Room</span>
          <strong>{project?.title ? `《${project.title}》` : '新剧本项目'}</strong>
        </div>
        <div className="status-strip">
          <label className="model-select">
            <span>模型</span>
            <select value={selectedModel} onChange={(event) => setSelectedModel(event.target.value as ModelName)}>
              {(operations?.model.options ?? [{ value: selectedModel, label: selectedModel }]).map((item) => (
                <option key={item.value} value={item.value}>{item.label}</option>
              ))}
            </select>
          </label>
          <span>{project?.review_status ?? 'draft'}</span>
        </div>
      </header>

      <div className="studio-layout">
        <aside className="process-rail">
          <span className="rail-label">Script Pipeline</span>
          <button type="button" className="new-project" onClick={resetProject}>
            <span className="step-no">+</span>
            <Plus size={17} />
            <span>
              <small>Create</small>
              新建剧本
            </span>
            <i>new</i>
          </button>
          {(Object.keys(pageMeta) as PageKey[]).map((key, index) => {
            const Icon = pageMeta[key].icon
            const ready = key === 'requirements' || Boolean(project?.[key as GenerationStage])
            return (
              <button className={page === key ? 'active' : ''} key={key} type="button" onClick={() => setPage(key)}>
                <span className="step-no">{String(index + 1).padStart(2, '0')}</span>
                <Icon size={17} />
                <span>
                  <small>{pageMeta[key].eyebrow}</small>
                  {pageMeta[key].label}
                </span>
                <i>{ready ? 'ready' : 'empty'}</i>
              </button>
            )
          })}
          <HistoryPanel history={history} activeId={project?.id} onLoad={loadProject} onDelete={(id) => void removeProject(id)} />
        </aside>

        <section className="page-surface">
          <PageHeader page={page} />
          {error ? <div className="error">{error}</div> : null}
          {page === 'requirements' ? (
            <RequirementsPage
              loading={loading}
              requirements={requirements}
              setRequirements={setRequirements}
              onSubmit={submitRequirements}
              onOneClick={() => setOneClickDialog(true)}
            />
          ) : null}
          {page === 'inspiration' ? (
            <StagePage
              title="剧本灵感"
              kicker="先定调性、情绪价值和三段式推进。"
              output={activeOutput}
              loading={loading}
              actionLabel={project?.inspiration ? '重新生成灵感' : '生成灵感'}
              onAction={() => void runStage('inspiration')}
              project={project}
              notes={notes}
              setNotes={setNotes}
              executionNodes={executionNodes}
            />
          ) : null}
          {page === 'outline' ? (
            <StagePage
              title="分集大纲"
              kicker="把概念拆成集数、单元、卡点和结尾钩子。"
              output={activeOutput}
              loading={loading}
              actionLabel={project?.outline ? `继续生成至第 ${outlineTarget} 集` : `生成至第 ${outlineTarget} 集`}
              onAction={() => setEpisodeDialog('outline')}
              project={project}
              notes={notes}
              setNotes={setNotes}
              episodeControl={
                <EpisodeTarget
                  label="大纲生成至"
                  value={outlineTarget}
                  max={project?.requirements.total_episodes ?? requirements.total_episodes}
                  onChange={setOutlineTarget}
                />
              }
              aside={<BeatBoard project={project} />}
              groupByEpisode
              executionNodes={executionNodes}
              continueLabel={project?.outline ? `继续生成更多集数（当前已至第 ${project.outline_until_episode || 0} 集）` : undefined}
              onContinue={project?.outline ? continueOutline : undefined}
            />
          ) : null}
          {page === 'script' ? (
            <ScriptPage
              output={activeOutput}
              loading={loading}
              project={project}
              notes={notes}
              setNotes={setNotes}
              episodeNumber={episodeNumber}
              setEpisodeNumber={setEpisodeNumber}
              scriptStart={scriptStart}
              scriptEnd={scriptEnd}
              setScriptStart={setScriptStart}
              setScriptEnd={setScriptEnd}
              onGenerate={() => setEpisodeDialog('script')}
              onGenerateRange={() => void runStage('script', { episode: scriptStart, episodeEnd: scriptEnd })}
              reviewNote={reviewNote}
              setReviewNote={setReviewNote}
              review={review}
              executionNodes={executionNodes}
              onContinue={continueScript}
            />
          ) : null}
        </section>
      </div>
      {episodeDialog ? (
        <EpisodeGenerateDialog
          stage={episodeDialog}
          value={episodeDialog === 'outline' ? outlineTarget : episodeNumber}
          max={project?.requirements.total_episodes ?? requirements.total_episodes}
          loading={loading}
          onChange={episodeDialog === 'outline' ? setOutlineTarget : setEpisodeNumber}
          onClose={() => setEpisodeDialog(null)}
          onConfirm={(episode) => {
            setEpisodeDialog(null)
            if (episodeDialog === 'script') {
              setScriptStart(episode)
              setScriptEnd(episode)
            }
            void runStage(episodeDialog, { episode })
          }}
        />
      ) : null}
      {oneClickDialog ? (
        <OneClickDialog
          outlineTarget={oneClickOutlineTarget}
          scriptTarget={oneClickScriptTarget}
          max={requirements.total_episodes}
          loading={loading}
          onOutlineChange={setOneClickOutlineTarget}
          onScriptChange={setOneClickScriptTarget}
          onClose={() => setOneClickDialog(false)}
          onConfirm={() => void runOneClick(oneClickOutlineTarget, oneClickScriptTarget)}
        />
      ) : null}
    </main>
  )
}

function PageHeader({ page }: { page: PageKey }) {
  const meta = pageMeta[page]
  const Icon = meta.icon
  return (
    <div className="page-header">
      <div>
        <span className="folio">{meta.eyebrow}</span>
        <h1><Icon size={30} />{meta.label}</h1>
      </div>
    </div>
  )
}

function RequirementsPage({
  loading,
  requirements,
  setRequirements,
  onSubmit,
  onOneClick,
}: {
  loading: boolean
  requirements: CoreRequirements
  setRequirements: (value: CoreRequirements) => void
  onSubmit: (event?: FormEvent) => Promise<void>
  onOneClick: () => void
}) {
  const [summaryCollapsed, setSummaryCollapsed] = useState(false)
  const coreSummary = buildCoreSummary(requirements)
  const coreDraft = requirements.core_text || coreSummary
  const commit = (patch: Partial<CoreRequirements>) => {
    setRequirements(withCoreSummary({ ...requirements, ...patch }))
  }
  const randomizeAll = () => {
    // 保持受众、类型、剧本格式不变
    const theme = pick(optionSets.themes.filter((item) => item !== '随机'))
    const style = pick(optionSets.styles.filter((item) => item !== '随机'))
    const has_golden_finger = Math.random() > .45
    const next: CoreRequirements = {
      ...requirements,
      // audience, script_type, format 保持不变
      style,
      era: pick(optionSets.eras),
      theme,
      emotion: pick(optionSets.emotions.filter((item) => item !== '随机')),
      time_background: pick(optionSets.backgrounds.filter((item) => item !== '随机')),
      has_golden_finger,
      golden_finger_type: has_golden_finger ? pick(optionSets.goldenFinger.filter((item) => item !== '无')) : '无',
      title_structure: pick(optionSets.titleStructures),
      heroine: pick(optionSets.heroines.filter((item) => item !== '随机')),
      heroine_job: pick(optionSets.heroineJobs),
      hero: pick(optionSets.heroes.filter((item) => item !== '随机')),
      hero_job: pick(optionSets.heroJobs),
      villain: pick(optionSets.villains.filter((item) => item !== '随机')),
    }
    setRequirements(withCoreSummary(next))
  }

  return (
    <form className="brief-page" onSubmit={onSubmit}>
      <section className={`brief-summary ${summaryCollapsed ? 'collapsed' : ''}`}>
        <div className="summary-head">
          <div>
            <h2>核心要求</h2>
            <p>由下方详细设定实时同步，也可以手动补充或改写。标题会在剧本灵感页生成。</p>
          </div>
          <div className="summary-actions">
            <button type="button" className="secondary-action" onClick={() => setSummaryCollapsed(!summaryCollapsed)}>{summaryCollapsed ? '展开核心' : '折叠核心'}</button>
            <button type="button" className="secondary-action" onClick={randomizeAll}><Shuffle size={16} />随机</button>
            <button type="button" className="one-click-btn" onClick={onOneClick} disabled={loading}>
              {loading ? <Loader2 className="spin" size={17} /> : <Play size={17} />}
              一键生成
            </button>
            <button disabled={loading}>
              {loading ? <Loader2 className="spin" size={17} /> : <Wand2 size={17} />}
              生成剧本灵感
            </button>
          </div>
        </div>
        <textarea value={coreDraft} rows={13} onChange={(event) => setRequirements({ ...requirements, core_text: event.target.value })} />
        <small>{coreDraft.length}/8000 · 标题不在此处填写</small>
      </section>

      <section className="brief-editor">
        <div className="section-title">
          <span>01</span>
          <h2>更多详细设定</h2>
        </div>
        <details className="setting-block" open>
          <summary><SettingSummary title="基础参数" values={[requirements.audience, requirements.script_type, `${requirements.total_episodes}集`, `${requirements.duration_minutes}分钟`]} /></summary>
          <div className="brief-grid">
            <Segment label="受众" value={requirements.audience} values={optionSets.audience} onChange={(value) => commit({ audience: value as CoreRequirements['audience'] })} />
            <Segment label="类型" value={requirements.script_type} values={optionSets.scriptType} onChange={(value) => commit({ script_type: value as CoreRequirements['script_type'] })} />
            <FormatSegment
              label="剧本格式"
              value={requirements.format}
              customValue={requirements.custom_format}
              values={optionSets.format}
              onChange={(format, custom_format) => commit({ format, custom_format })}
            />
            <NumberStepper label="集数" value={requirements.total_episodes} min={1} max={120} onChange={(total_episodes) => commit({ total_episodes })} />
            <NumberStepper label="一卡集数" value={requirements.act1_episodes} min={1} max={40} onChange={(act1_episodes) => commit({ act1_episodes })} />
            <NumberStepper label="二卡集数" value={requirements.act2_episodes} min={1} max={80} onChange={(act2_episodes) => commit({ act2_episodes })} />
            <NumberStepper label="每集时长" value={requirements.duration_minutes} min={1} max={10} suffix="分钟" onChange={(duration_minutes) => commit({ duration_minutes })} />
          </div>
        </details>

        <details className="setting-block">
          <summary><SettingSummary title="题材与机制" values={[requirements.theme, requirements.has_golden_finger ? requirements.golden_finger_type : '无金手指', requirements.title_structure]} /></summary>
          <div className="tag-matrix">
            <TagGroup title="题材" value={requirements.theme} tags={optionSets.themes} onChange={(theme) => theme === '随机' ? commit({ theme: pick(optionSets.themes.filter((item) => item !== '随机')) }) : commit({ theme })} />
            <ToggleGroup title="是否出现金手指" value={requirements.has_golden_finger ? '是' : '否'} values={['是', '否']} onChange={(value) => commit({ has_golden_finger: value === '是', golden_finger_type: value === '是' ? requirements.golden_finger_type === '无' ? '职业类系统' : requirements.golden_finger_type : '无' })} />
            <TagGroup title="金手指类型" value={requirements.golden_finger_type} tags={optionSets.goldenFinger} onChange={(golden_finger_type) => commit({ golden_finger_type, has_golden_finger: golden_finger_type !== '无' })} />
            <TagGroup title="标题结构" value={requirements.title_structure} tags={optionSets.titleStructures} onChange={(title_structure) => commit({ title_structure })} />
          </div>
        </details>

        <details className="setting-block">
          <summary><SettingSummary title="风格与世界" values={[requirements.style, requirements.era, requirements.time_background, requirements.emotion]} /></summary>
          <div className="tag-matrix">
            <TagGroup title="风格" value={requirements.style} tags={optionSets.styles} onChange={(style) => style === '随机' ? commit({ style: pick(optionSets.styles.filter((item) => item !== '随机')) }) : commit({ style })} />
            <TagGroup title="年代" value={requirements.era} tags={optionSets.eras} onChange={(era) => commit({ era })} />
            <TagGroup title="时空背景" value={requirements.time_background} tags={optionSets.backgrounds} onChange={(time_background) => time_background === '随机' ? commit({ time_background: pick(optionSets.backgrounds.filter((item) => item !== '随机')) }) : commit({ time_background })} />
            <TagGroup title="情节" value={requirements.emotion} tags={optionSets.emotions} onChange={(emotion) => emotion === '随机' ? commit({ emotion: pick(optionSets.emotions.filter((item) => item !== '随机')) }) : commit({ emotion })} />
          </div>
        </details>

        <details className="setting-block">
          <summary><SettingSummary title="人物人设" values={[requirements.heroine, requirements.hero || '男主未设', requirements.villain]} /></summary>
          <div className="tag-matrix">
            <TagGroup title="女主人设" value={requirements.heroine} tags={optionSets.heroines} onChange={(heroine) => heroine === '随机' ? commit({ heroine: pick(optionSets.heroines.filter((item) => item !== '随机')) }) : commit({ heroine })} />
            <TagGroup title="男主人设" value={requirements.hero || '随机'} tags={optionSets.heroes} onChange={(hero) => hero === '随机' ? commit({ hero: pick(optionSets.heroes.filter((item) => item !== '随机')) }) : commit({ hero })} />
            <TagGroup title="反派人设" value={requirements.villain} tags={optionSets.villains} onChange={(villain) => villain === '随机' ? commit({ villain: pick(optionSets.villains.filter((item) => item !== '随机')) }) : commit({ villain })} />
          </div>
        </details>

        <details className="setting-block">
          <summary><SettingSummary title="身份职业" values={[requirements.heroine_job || '女主未设', requirements.hero_job || '男主未设']} /></summary>
          <div className="tag-matrix">
            <TagGroup title="女主身份职业" value={requirements.heroine_job} tags={optionSets.heroineJobs} onChange={(heroine_job) => commit({ heroine_job })} />
            <TagGroup title="男主身份职业" value={requirements.hero_job} tags={optionSets.heroJobs} onChange={(hero_job) => commit({ hero_job })} />
          </div>
        </details>

        <footer className="brief-footer compact">
        </footer>
      </section>
    </form>
  )
}

function StagePage({
  title,
  kicker,
  output,
  loading,
  actionLabel,
  onAction,
  project,
  notes,
  setNotes,
  episodeControl,
  aside,
  groupByEpisode = false,
  executionNodes,
  continueLabel,
  onContinue,
}: {
  title: string
  kicker: string
  output: string
  loading: boolean
  actionLabel: string
  onAction: () => void
  project: ScriptProject | null
  notes: string
  setNotes: (value: string) => void
  episodeControl?: ReactNode
  aside?: ReactNode
  groupByEpisode?: boolean
  executionNodes: ExecutionNode[]
  continueLabel?: string
  onContinue?: () => void
}) {
  return (
    <div className="stage-page">
      <section className="document-pane">
        <div className="doc-toolbar">
          <div>
            <span>{project?.title ? `《${project.title}》》` : '尚未生成项目'}</span>
            <strong>{title}</strong>
          </div>
          <small>{output.length} 字</small>
        </div>
        {groupByEpisode ? (
          <EpisodeDocument text={output} emptyText={kicker} projectTitle={project?.title} />
        ) : <pre>{output || kicker}</pre>}
      </section>
      <aside className="side-desk">
        <AgentTrace project={project} nodes={executionNodes} loading={loading} />
        {episodeControl}
        <label className="notes-box">
          <span>本轮修改意见</span>
          <textarea value={notes} onChange={(event) => setNotes(event.target.value)} placeholder="例如：更狠、更克制、反派动机提前埋..." />
        </label>
        <button className="primary-action" onClick={onAction} disabled={loading}>
          {loading ? <Loader2 className="spin" size={17} /> : <Sparkles size={17} />}
          {actionLabel}
        </button>
        {continueLabel && onContinue ? (
          <button className="continue-action" onClick={onContinue} disabled={loading || !project}>
            {loading ? <Loader2 className="spin" size={17} /> : <Play size={17} />}
            {continueLabel}
          </button>
        ) : null}
        {aside}
        <QualityPanel project={project} />
        <CitationList project={project} />
      </aside>
    </div>
  )
}

function ScriptPage({
  output,
  loading,
  project,
  notes,
  setNotes,
  episodeNumber,
  setEpisodeNumber,
  scriptStart,
  scriptEnd,
  setScriptStart,
  setScriptEnd,
  onGenerate,
  onGenerateRange,
  reviewNote,
  setReviewNote,
  review,
  executionNodes,
  onContinue,
}: {
  output: string
  loading: boolean
  project: ScriptProject | null
  notes: string
  setNotes: (value: string) => void
  episodeNumber: number
  setEpisodeNumber: (value: number) => void
  scriptStart: number
  scriptEnd: number
  setScriptStart: (value: number) => void
  setScriptEnd: (value: number) => void
  onGenerate: () => void
  onGenerateRange: () => void
  reviewNote: string
  setReviewNote: (value: string) => void
  review: (decision: 'approve' | 'revise' | 'return') => Promise<void>
  executionNodes: ExecutionNode[]
  onContinue: () => void
}) {
  const maxEpisode = project?.requirements.total_episodes ?? 120
  const rangeEnd = Math.max(scriptStart, scriptEnd)
  const generatedEpisodes = Object.keys(project?.episode_scripts ?? {}).map(Number).sort((a, b) => a - b)
  const allScripts = generatedEpisodes
    .map((episode) => project?.episode_scripts?.[String(episode)] || '')
    .filter(Boolean)
    .join('\n\n')
  return (
    <div className="script-page">
      <section className="document-pane screenplay">
        <div className="doc-toolbar">
          <div>
            <span>{project?.title ? `《${project.title}》` : '尚未生成项目'}</span>
            <strong>第 {episodeNumber} 集正文</strong>
          </div>
          <small>{output.length} 字</small>
        </div>
        <EpisodeDocument
          text={allScripts || output}
          emptyText="选择集数，生成标准剧本正文。"
          activeEpisode={episodeNumber}
          projectTitle={project?.title}
        />
      </section>
      <aside className="side-desk">
        <AgentTrace project={project} nodes={executionNodes} loading={loading} />
        <div className="episode-picker">
          <label>目标集数</label>
          <input type="number" min={1} max={maxEpisode} value={episodeNumber} onChange={(event) => setEpisodeNumber(clampNumber(Number(event.target.value), 1, maxEpisode))} />
        </div>
        <EpisodeTarget label="正文生成第" value={episodeNumber} max={maxEpisode} onChange={setEpisodeNumber} />
        <section className="episode-range">
          <span>批量正文</span>
          <div>
            <label>
              起
              <input type="number" min={1} max={maxEpisode} value={scriptStart} onChange={(event) => setScriptStart(clampNumber(Number(event.target.value), 1, maxEpisode))} />
            </label>
            <label>
              至
              <input type="number" min={scriptStart} max={maxEpisode} value={scriptEnd} onChange={(event) => setScriptEnd(clampNumber(Number(event.target.value), scriptStart, maxEpisode))} />
            </label>
          </div>
          <button type="button" onClick={onGenerateRange} disabled={loading || !project}>
            {loading ? <Loader2 className="spin" size={17} /> : <PenLine size={17} />}
            生成第 {scriptStart}-{rangeEnd} 集
          </button>
        </section>
        <label className="notes-box">
          <span>正文修改意见</span>
          <textarea value={notes} onChange={(event) => setNotes(event.target.value)} placeholder="例如：台词更短、结尾反转更冷、场景更具象..." />
        </label>
        <button className="primary-action" onClick={onGenerate} disabled={loading}>
          {loading ? <Loader2 className="spin" size={17} /> : <PenLine size={17} />}
          {project?.episode_scripts?.[String(episodeNumber)] ? '重新生成本集' : '生成本集'}
        </button>
        {generatedEpisodes.length > 0 ? (
          <button className="continue-action" onClick={onContinue} disabled={loading}>
            {loading ? <Loader2 className="spin" size={17} /> : <Play size={17} />}
            继续生成更多（当前已生成 {generatedEpisodes.length} / {maxEpisode} 集）
          </button>
        ) : null}
        <section className="episode-history">
          <h3><Database size={16} />已生成正文</h3>
          {generatedEpisodes.length ? (
            <div>
              {generatedEpisodes.map((episode) => (
                <button type="button" className={episodeNumber === episode ? 'active' : ''} key={episode} onClick={() => setEpisodeNumber(episode)}>
                  第 {episode} 集
                </button>
              ))}
            </div>
          ) : <p className="empty">还没有生成单集正文。</p>}
        </section>
        <section className="editor-board">
          <h3><FileText size={16} />主编批注</h3>
          <textarea value={reviewNote} onChange={(event) => setReviewNote(event.target.value)} placeholder="填写主编意见..." />
          <div>
            <button onClick={() => void review('return')} disabled={!project || loading}>退回</button>
            <button onClick={() => void review('revise')} disabled={!project || loading}>修改</button>
            <button onClick={() => void review('approve')} disabled={!project || loading}><Check size={14} />通过</button>
          </div>
        </section>
        <QualityPanel project={project} />
      </aside>
    </div>
  )
}

function applyAgentProgress(nodes: ExecutionNode[], agent: AgentResult): ExecutionNode[] {
    const next = nodes.map((node) => ({ ...node }))

    // 找到当前 agent 在列表中的位置（未完成或未警告的）
    let index = next.findIndex((node) => node.name === agent.name && node.status !== 'done' && node.status !== 'warning')

    // 如果找不到，可能是新的 agent，添加到末尾
    if (index < 0) {
      index = next.length
      next.push({ name: agent.name, role: '', summary: '', findings: [], status: 'queued' })
    }

    // 将之前的所有 'running' 状态改为 'done'（因为当前 agent 已经完成）
    for (let before = 0; before < index; before += 1) {
      if (next[before].status === 'running') next[before].status = 'done'
    }

    // 设置当前 agent 为完成或警告状态
    const warning = agent.status === 'needs_review' || agent.role.includes('告警')
    next[index] = {
      name: agent.name,
      role: agent.role,
      summary: agent.summary,
      findings: agent.findings,
      status: warning ? 'warning' : 'done',
    }

    // 找下一个 queued 的节点，设置为 running
    const following = next.findIndex((node, nodeIndex) => nodeIndex > index && node.status === 'queued')
    if (following >= 0) {
      next[following].status = 'running'
    }

    return next
  }

function traceFromProject(project: ScriptProject | null): ExecutionNode[] {
  return (project?.agents ?? []).map((agent) => ({
    name: agent.name,
    role: agent.role,
    summary: agent.summary,
    findings: agent.findings,
    status: agent.status === 'needs_review' || agent.role.includes('告警') ? 'warning' : 'done',
  }))
}

function AgentTrace({ project, nodes, loading }: { project: ScriptProject | null; nodes: ExecutionNode[]; loading: boolean }) {
  const visibleNodes = nodes.length ? nodes : traceFromProject(project)
  const [expanded, setExpanded] = useState(false)

  // 找出正在运行的节点索引
  const runningIndex = visibleNodes.findIndex((node) => node.status === 'running')
  const hasRunning = runningIndex !== -1

  // 计算默认显示的节点范围（最新 5 个）
  const defaultNodes = visibleNodes.slice(-5)
  const runningInDefault = defaultNodes.some((node) => node.status === 'running')

  // 如果正在运行的节点不在默认显示范围内，确保它显示
  // 显示：运行节点 + 最新 5 个节点
  let displayNodes: ExecutionNode[]
  let hiddenCount: number

  if (expanded) {
    displayNodes = visibleNodes
    hiddenCount = 0
  } else if (hasRunning && !runningInDefault) {
    // 运行节点不在最新 5 个，需要显示运行节点 + 最新 5 个（去重）
    // 合并并去重（运行节点可能已经包含在其他节点中）
    const allIndices = new Set([runningIndex, ...visibleNodes.slice(-5).map((_, i) => visibleNodes.length - 5 + i)])
    displayNodes = [...allIndices].sort((a, b) => a - b).map((i) => visibleNodes[i])
    hiddenCount = visibleNodes.length - displayNodes.length
  } else {
    displayNodes = defaultNodes
    hiddenCount = visibleNodes.length - 5
  }

  return (
    <section
      className={`inspector agent-chain ${loading && hasRunning ? 'running-active' : ''}`}
      data-testid="agent-execution-chain"
      aria-live="polite"
      aria-busy={loading && hasRunning}
    >
      <header>
        <h3><Bot size={16} />Agent 执行链</h3>
        <span>{loading ? '运行中' : visibleNodes.length ? '已完成' : '等待启动'}</span>
      </header>
      <div className="chain-list">
      {hiddenCount > 0 && !expanded && (
        <button className="chain-expand-btn" onClick={() => setExpanded(true)}>
          展开更早的 {hiddenCount} 个节点
        </button>
      )}
      {displayNodes.map((node, index) => (
        <article
          className={`chain-node ${node.status}`}
          key={`${node.name}-${index}`}
          aria-current={node.status === 'running' ? 'step' : undefined}
        >
          <span className="chain-marker" aria-label={node.status}>
            {node.status === 'done' ? <CheckCircle2 size={17} /> : node.status === 'warning' ? <TriangleAlert size={17} /> : <Circle size={15} />}
          </span>
          <div>
            <strong>{node.name}</strong>
            {node.role || node.summary ? <p>{[node.role, node.summary].filter(Boolean).join(' · ')}</p> : <p>{node.status === 'running' ? '正在处理当前节点…' : '等待上游节点'}</p>}
            {node.findings.length ? <details><summary>查看节点结论</summary><p>{node.findings.join('；')}</p></details> : null}
          </div>
        </article>
      ))}
      {expanded && visibleNodes.length > 5 && (
        <button className="chain-expand-btn" onClick={() => setExpanded(false)}>
          折叠
        </button>
      )}
      </div>
      {!visibleNodes.length ? <p className="empty">生成时将显示节点进度。</p> : null}
    </section>
  )
}

const qualityLabels: Record<string, string> = {
  requirement_fit: '需求契合',
  pacing_hooks: '节奏钩子',
  character_logic: '人物逻辑',
  global_continuity: '全局连续',
  emotion_conflict: '情绪冲突',
  filmability: '可拍性',
  originality_rag: '原创合规',
}

function QualityPanel({ project }: { project: ScriptProject | null }) {
  const report = project?.quality_reports?.at(-1)
  if (!report) {
    return (
      <section className="quality-panel empty-quality">
        <h3><Gauge size={16} />质量审校</h3>
        <p>候选稿生成后由独立评分 Agent 审核。</p>
      </section>
    )
  }
  return (
    <section className={`quality-panel ${report.passed ? 'passed' : 'blocked'}`}>
      <header>
        <div>
          <h3><Gauge size={16} />质量审校</h3>
          <span>第 {report.attempt} 轮 · {report.passed ? '质量通过' : '已发布，建议复核'}</span>
        </div>
        <strong>{report.total_score.toFixed(1)}<small>/10</small></strong>
      </header>
      <div className="quality-lenses">
        <span>阶段质量 <b>{report.local_score.toFixed(1)}</b></span>
        <span>全局质量 <b>{report.global_score.toFixed(1)}</b></span>
      </div>
      <div className="quality-dimensions">
        {Object.entries(report.dimensions).map(([key, value]) => (
          <div key={key}><span>{qualityLabels[key] ?? key}</span><b>{value.toFixed(1)}</b></div>
        ))}
      </div>
      {report.issues.length ? <p className="quality-issue">{report.issues[0]}</p> : null}
      {project?.quality_status === 'blocked' && project.review_candidate ? (
        <details className="review-candidate">
          <summary>查看已发布的复核版本</summary>
          <pre>{project.review_candidate}</pre>
        </details>
      ) : null}
    </section>
  )
}

function CitationList({ project }: { project: ScriptProject | null }) {
  return (
    <section className="inspector">
      <h3><BookOpenText size={16} />案例参考</h3>
      {(project?.citations ?? []).slice(0, 4).map((item) => (
        <article key={item.chunk_id}>
          <strong>{item.title}</strong>
          <p>{item.source} · score {item.score}</p>
        </article>
      ))}
      {!project?.citations.length ? <p className="empty">仅学习结构与风格，不照抄案例原文。</p> : null}
    </section>
  )
}

function BeatBoard({ project }: { project: ScriptProject | null }) {
  const requirements = project?.requirements
  const beats = [
    ['开篇', '1', '强情绪压迫，10 秒内给爆点'],
    ['一卡', String(requirements?.act1_episodes ?? 10), '第一次反杀或身份错位'],
    ['二卡', String(requirements?.act2_episodes ?? 30), '主矛盾升级到不可回头'],
    ['终局', String(requirements?.total_episodes ?? 60), '规则重建与代价兑现'],
  ]
  return (
    <section className="beat-board">
      {beats.map(([name, episode, note]) => (
        <div key={name}>
          <span>{name}</span>
          <strong>EP {episode}</strong>
          <p>{note}</p>
        </div>
      ))}
    </section>
  )
}

function EpisodeGenerateDialog({
  stage,
  value,
  max,
  loading,
  onChange,
  onClose,
  onConfirm,
}: {
  stage: GenerationStage
  value: number
  max: number
  loading: boolean
  onChange: (value: number) => void
  onClose: () => void
  onConfirm: (episode: number) => void
}) {
  const title = stage === 'outline' ? '生成分集大纲' : '生成剧本正文'
  const label = stage === 'outline' ? '生成至第几集' : '生成第几集正文'
  return (
    <div className="modal-layer" role="dialog" aria-modal="true" aria-label={title}>
      <section className="episode-dialog">
        <div>
          <span className="folio">Episode Target</span>
          <h2>{title}</h2>
          <p>最大集数来自核心要求：共 {max} 集。后续可以继续选择更靠后的集数生成。</p>
        </div>
        <EpisodeTarget label={label} value={value} max={max} onChange={onChange} />
        <div className="dialog-actions">
          <button type="button" className="secondary-action" onClick={onClose}>取消</button>
          <button type="button" onClick={() => onConfirm(clampNumber(value, 1, max))} disabled={loading}>
            {loading ? <Loader2 className="spin" size={17} /> : <Sparkles size={17} />}
            确认生成
          </button>
        </div>
      </section>
    </div>
  )
}

function OneClickDialog({
  outlineTarget,
  scriptTarget,
  max,
  loading,
  onOutlineChange,
  onScriptChange,
  onClose,
  onConfirm,
}: {
  outlineTarget: number
  scriptTarget: number
  max: number
  loading: boolean
  onOutlineChange: (value: number) => void
  onScriptChange: (value: number) => void
  onClose: () => void
  onConfirm: () => void
}) {
  return (
    <div className="modal-layer" role="dialog" aria-modal="true" aria-label="一键生成">
      <section className="episode-dialog one-click-dialog">
        <div>
          <span className="folio">One-Click Pipeline</span>
          <h2>一键生成</h2>
          <p>依次生成灵感、分集大纲、剧本正文。生成完成后可继续添加更多集数。</p>
        </div>
        <EpisodeTarget label="大纲生成至" value={outlineTarget} max={max} onChange={onOutlineChange} />
        <EpisodeTarget label="正文生成第" value={scriptTarget} max={max} onChange={onScriptChange} />
        <p className="one-click-note">提示：一键生成将依次执行三个阶段，耗时较长。生成过程中请勿关闭页面。</p>
        <div className="dialog-actions">
          <button type="button" className="secondary-action" onClick={onClose}>取消</button>
          <button type="button" onClick={onConfirm} disabled={loading}>
            {loading ? <Loader2 className="spin" size={17} /> : <Play size={17} />}
            开始一键生成
          </button>
        </div>
      </section>
    </div>
  )
}

function EpisodeTarget({ label, value, max, onChange }: { label: string; value: number; max: number; onChange: (value: number) => void }) {
  return (
    <section className="episode-target">
      <span>{label}</span>
      <div>
        <button type="button" onClick={() => onChange(1)}>1</button>
        <input type="number" min={1} max={max} value={value} onChange={(event) => onChange(clampNumber(Number(event.target.value), 1, max))} />
        <button type="button" onClick={() => onChange(max)}>最大 {max}</button>
      </div>
    </section>
  )
}

function HistoryPanel({
  history,
  activeId,
  onLoad,
  onDelete,
}: {
  history: ScriptProject[]
  activeId?: string
  onLoad: (project: ScriptProject) => void
  onDelete: (id: string) => void
}) {
  const [query, setQuery] = useState('')
  const normalizedQuery = query.trim().toLowerCase()
  const filteredHistory = useMemo(() => {
    if (!normalizedQuery) return history
    return history.filter((item) => {
      const haystack = [
        item.title,
        item.model_name,
        item.requirements.theme,
        item.requirements.emotion,
        item.requirements.style,
        item.requirements.time_background,
        `${Object.keys(item.episode_scripts ?? {}).length}/${item.requirements.total_episodes}`,
      ].join(' ').toLowerCase()
      return haystack.includes(normalizedQuery)
    })
  }, [history, normalizedQuery])
  return (
    <section className="history-panel">
      <h3><Database size={15} />剧本历史</h3>
      <label className="history-search">
        <span>搜索历史</span>
        <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="标题 / 题材 / 情节" />
      </label>
      {filteredHistory.length ? filteredHistory.map((item) => (
        <article className={activeId === item.id ? 'active' : ''} key={item.id}>
          <button type="button" onClick={() => onLoad(item)}>
            <strong>{item.title && item.title !== '待生成标题' ? `《${item.title}》` : '未命名剧本'}</strong>
            <span>{item.model_name} · {Object.keys(item.episode_scripts ?? {}).length}/{item.requirements.total_episodes} 集</span>
          </button>
          <button type="button" aria-label="删除剧本" onClick={() => onDelete(item.id)}><Trash2 size={14} /></button>
        </article>
      )) : <p>{history.length ? '没有匹配的历史。' : '暂无历史。生成灵感后会自动入库。'}</p>}
    </section>
  )
}

function Segment({ label, value, values, onChange }: { label: string; value: string; values: string[]; onChange: (value: string) => void }) {
  return <div className="segment"><span>{label}</span>{values.map((item) => <button type="button" className={value === item ? 'active' : ''} onClick={() => onChange(item)} key={item}>{item}</button>)}</div>
}

function FormatSegment({ label, value, customValue, values, onChange }: { label: string; value: string; customValue: string; values: string[]; onChange: (format: string, custom_format?: string) => void }) {
  const [showCustomInput, setShowCustomInput] = useState(value === '自定义格式')
  const handleFormatChange = (format: string) => {
    if (format === '自定义格式') {
      setShowCustomInput(true)
      onChange(format, customValue || '')
    } else {
      setShowCustomInput(false)
      onChange(format, '')
    }
  }
  const handleCustomChange = (custom: string) => {
    onChange('自定义格式', custom)
  }
  return (
    <div className="segment format-segment">
      <span>{label}</span>
      <div className="format-buttons">
        {values.map((item) => <button type="button" className={value === item ? 'active' : ''} onClick={() => handleFormatChange(item)} key={item}>{item}</button>)}
      </div>
      {showCustomInput && (
        <div className="custom-format-input">
          <input
            type="text"
            value={customValue}
            onChange={(e) => handleCustomChange(e.target.value)}
            placeholder="输入自定义剧本格式，如：小说式、网文式、对话流..."
          />
        </div>
      )}
    </div>
  )
}

function SettingSummary({ title, values }: { title: string; values: string[] }) {
  return (
    <span className="setting-summary">
      <strong>{title}</strong>
      <em>{values.filter(Boolean).slice(0, 5).join(' / ')}</em>
    </span>
  )
}

function ToggleGroup({ title, value, values, onChange }: { title: string; value: string; values: string[]; onChange: (value: string) => void }) {
  return <div className="tag-group compact"><strong>{title}</strong><div>{values.map((item) => <button type="button" className={value === item ? 'active' : ''} onClick={() => onChange(item)} key={item}>{item}</button>)}</div></div>
}

function NumberStepper({ label, value, min, max, suffix, onChange }: { label: string; value: number; min: number; max: number; suffix?: string; onChange: (value: number) => void }) {
  const change = (next: number) => onChange(Math.max(min, Math.min(max, next)))
  return (
    <div className="number-stepper">
      <span>{label}</span>
      <div>
        <button type="button" onClick={() => change(min)}>最小</button>
        <button type="button" onClick={() => change(value - 1)}>-</button>
        <label className="inline-number">
          <input type="number" min={min} max={max} value={value} onChange={(event) => change(Number(event.target.value))} />
          {suffix ? <small>{suffix}</small> : null}
        </label>
        <button type="button" onClick={() => change(value + 1)}>+</button>
        <button type="button" onClick={() => change(max)}>最大</button>
      </div>
    </div>
  )
}

function TagGroup({ title, value, tags, onChange }: { title: string; value: string; tags: string[]; onChange: (value: string) => void }) {
  return <div className="tag-group"><strong>{title}</strong><div>{tags.map((tag) => <button type="button" className={value === tag ? 'active' : ''} onClick={() => onChange(tag)} key={tag}>{tag}</button>)}</div></div>
}

export default App
