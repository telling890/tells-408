from __future__ import annotations

import json
from pathlib import Path
import sqlite3

from .database import json_dump


LAB_URL = "https://telling890.github.io/structure-lab/"
SORTING_LABS = (
    ("直接插入排序", "insertion-sort"),
    ("简单选择排序", "selection-sort"),
    ("希尔排序", "shell-sort"),
    ("基数排序", "radix-sort"),
    ("冒泡排序", "sorting"),
    ("快速排序", "quick-sort"),
    ("归并排序", "merge-sort"),
    ("堆排序", "heap-sort"),
    ("折半插入排序", "binary-insertion"),
    ("双向冒泡排序", "cocktail-sort"),
)

LABS_BY_TOPIC = (
    ("绪论与复杂度", "抽象数据类型与存储结构", (("数据结构合集目录", "collection"),)),
    ("线性结构", "顺序表与链表", (
        ("数组与顺序表", "array"), ("单链表", "linked"), ("链表的建立与编辑", "linked-edit"), ("双向与循环链表", "list-links"),
    )),
    ("线性结构", "栈、队列与递归", (("栈", "stack"), ("队列", "queue"), ("表达式转换与求值", "expression"))),
    ("树与二叉树", "二叉树遍历与线索二叉树", (
        ("树与完全二叉树", "tree-properties"), ("二叉树的存储", "tree-storage"), ("二叉树遍历", "traversal"),
        ("二叉树还原", "rebuild"), ("线索二叉树", "threaded-tree"),
    )),
    ("树与二叉树", "哈夫曼树、树与森林", (
        ("哈夫曼树与编码", "huffman"), ("树与森林的转换", "forest"), ("并查集", "union-find"),
    )),
    ("图", "图的存储与遍历", (("图的存储", "graph-storage"), ("图的遍历", "graph"))),
    ("图", "最短路径、最小生成树与拓扑排序", (
        ("最短路径", "shortest-path"), ("最小生成树", "mst"), ("拓扑排序", "topological"), ("AOE 网与关键路径", "critical-path"),
    )),
    ("查找与排序", "查找结构", (
        ("顺序查找与折半查找", "search"), ("二叉搜索树", "tree"), ("搜索树删除与检验", "bst-edit"), ("AVL 树", "avl"),
        ("红黑树", "red-black"), ("B 树", "b-tree"), ("B+ 树与区间查找", "b-plus"), ("哈希表", "hash"),
    )),
    ("查找与排序", "内部排序", SORTING_LABS),
)

SYSTEM_LABS = {
    "computer-organization": (
        ("定点数、补码与溢出", "补码加减与溢出", "co-twos"),
        ("浮点数与数据校验", "单精度与数据校验", "co-float-check"),
        ("Cache 映射与命中率", "Cache 映射与平均访问时间", "co-cache"),
        ("主存、虚拟存储与磁盘", "TLB 与磁盘访问时间", "co-memory"),
        ("指令格式与寻址方式", "指令格式与寻址", "co-addressing"),
        ("机器指令执行过程", "取指、译码与执行", "co-instruction"),
        ("数据通路与控制器", "单周期数据通路", "co-datapath"),
        ("指令流水线", "五级流水线与 RAW 冒险", "co-pipeline"),
        ("总线结构与性能", "总线仲裁与带宽", "co-bus"),
        ("中断与 DMA", "程序查询、中断与 DMA", "co-dma"),
    ),
    "operating-system": (
        ("进程状态与线程", "进程五状态转换", "os-process"),
        ("处理机调度", "CPU 调度与周转时间", "os-scheduling"),
        ("信号量与经典同步问题", "信号量与生产者消费者", "os-semaphore"),
        ("死锁与银行家算法", "银行家算法", "os-banker"),
        ("分页、分段与地址转换", "分页与分段地址转换", "os-address"),
        ("虚拟内存与页面置换", "页面置换", "os-page"),
        ("文件组织与目录", "目录与 inode", "os-directory"),
        ("外存分配与空闲空间管理", "外存分配与位示图", "os-blocks"),
        ("I/O 控制与缓冲", "单缓冲、双缓冲与循环缓冲", "os-buffer"),
        ("磁盘调度算法", "磁盘调度", "os-disk"),
    ),
    "computer-network": (
        ("网络体系结构与性能指标", "分组转发与端到端时延", "net-delay"),
        ("物理层编码与传输介质", "物理层波形与速率上界", "net-physical"),
        ("差错控制与滑动窗口", "CRC 与滑动窗口", "net-window"),
        ("以太网、交换与 VLAN", "交换机自学习与 VLAN", "net-switch"),
        ("IP 地址、子网与 CIDR", "IPv4 子网与 CIDR", "net-cidr"),
        ("路由协议与网络层辅助协议", "最长前缀匹配与 ARP", "net-route"),
        ("UDP、TCP 与可靠传输", "UDP、TCP 与序号重传", "net-transport"),
        ("流量控制与拥塞控制", "流量控制与拥塞控制", "net-congestion"),
        ("DNS 与 HTTP", "DNS、HTTP 与连接复用", "net-dns-http"),
        ("邮件、FTP 与常见应用协议", "邮件与 FTP 的通道", "net-application"),
    ),
}

COURSE_SEED = [
    {
        "name": "数据结构",
        "slug": "data-structure",
        "icon": "DS",
        "color": "#2563eb",
        "exam_weight": "约 45 分",
        "description": "以抽象数据类型、存储结构、算法复杂度和典型算法题为主线。",
        "chapters": [
            {
                "title": "绪论与复杂度",
                "summary": "建立算法分析语言，形成后续刷题的统一度量。",
                "difficulty": "低",
                "topics": [
                    {
                        "title": "时间复杂度与空间复杂度",
                        "priority": "A",
                        "minutes": 50,
                        "tags": ["复杂度", "算法分析"],
                        "goals": ["会用大 O 表示增长阶", "能分析循环、递归和分治的复杂度"],
                        "content": "## 核心抓手\n复杂度分析先看规模变量，再看基本操作次数。遇到递归式时，优先画递归树或写出主定理可套用的形式。\n\n## 复习建议\n把常见排序、查找、图算法的复杂度做成一张总表，刷题时反复回填。",
                        "question": {
                            "stem": "双重循环中，外层 i 从 1 到 n，内层 j 每次从 1 到 i，基本操作总次数是什么数量级？",
                            "answer": "O(n^2)",
                            "explanation": "总次数为 1 + 2 + ... + n = n(n+1)/2，因此增长阶为 O(n^2)。",
                        },
                    },
                    {
                        "title": "抽象数据类型与存储结构",
                        "priority": "B",
                        "minutes": 40,
                        "tags": ["ADT", "逻辑结构", "存储结构"],
                        "goals": ["区分逻辑结构和物理存储", "能解释顺序存储与链式存储的取舍"],
                        "content": "## 核心抓手\n先判断题目讨论的是逻辑关系还是机器中的存储方式。顺序存储强调随机访问，链式存储强调插入删除灵活。",
                    },
                ],
            },
            {
                "title": "线性结构",
                "summary": "顺序表、链表、栈、队列和串是程序设计题的高频底座。",
                "difficulty": "中",
                "topics": [
                    {
                        "title": "顺序表与链表",
                        "priority": "A",
                        "minutes": 70,
                        "tags": ["线性表", "链表", "程序题"],
                        "goals": ["会写插入、删除、逆置、合并等基本算法", "理解头结点、尾指针和边界条件"],
                        "content": "## 核心抓手\n链表题先确定是否带头结点，再处理空表、首元结点、尾结点三个边界。顺序表题重点关注移动次数和表长变化。",
                        "question": {
                            "stem": "在单链表中删除给定结点的直接后继，至少需要修改几个指针域？",
                            "answer": "通常只需修改 1 个指针域。",
                            "explanation": "令 p->next 指向待删结点的后继即可；释放结点内存是另一步操作，但不属于链表指针域修改。",
                        },
                    },
                    {
                        "title": "栈、队列与递归",
                        "priority": "A",
                        "minutes": 60,
                        "tags": ["栈", "队列", "递归", "表达式"],
                        "goals": ["掌握栈与队列的顺序和链式实现", "理解递归调用栈和表达式求值"],
                        "content": "## 核心抓手\n栈解决最近相关的问题，队列解决先进先出的调度问题。循环队列题必须先明确队空、队满判定方案。",
                        "question": {
                            "stem": "循环队列牺牲一个存储单元时，队满条件通常如何表示？",
                            "answer": "(rear + 1) % maxSize == front",
                            "explanation": "牺牲一个单元可以区分队空和队满；队空常写作 rear == front。",
                        },
                    },
                ],
            },
            {
                "title": "树与二叉树",
                "summary": "二叉树遍历、线索化、哈夫曼树和树森林转换经常组合考查。",
                "difficulty": "中",
                "topics": [
                    {
                        "title": "二叉树遍历与线索二叉树",
                        "priority": "A",
                        "minutes": 80,
                        "tags": ["二叉树", "遍历", "线索化"],
                        "goals": ["能由遍历序列还原二叉树", "理解前中后序递归与非递归写法"],
                        "content": "## 核心抓手\n前序确定根，中序划分左右子树，后序末尾确定根。线索二叉树的本质是利用空指针保存遍历前驱或后继。",
                    },
                    {
                        "title": "哈夫曼树、树与森林",
                        "priority": "B",
                        "minutes": 55,
                        "tags": ["哈夫曼", "WPL", "森林"],
                        "goals": ["会计算带权路径长度", "能完成树、森林与二叉树的转换"],
                        "content": "## 核心抓手\n哈夫曼构造每次选两个最小权值合并。树转二叉树时记住左孩子右兄弟规则。",
                    },
                ],
            },
            {
                "title": "图",
                "summary": "存储结构、遍历、最短路径、最小生成树和拓扑排序是核心模块。",
                "difficulty": "高",
                "topics": [
                    {
                        "title": "图的存储与遍历",
                        "priority": "A",
                        "minutes": 75,
                        "tags": ["邻接矩阵", "邻接表", "DFS", "BFS"],
                        "goals": ["能比较邻接矩阵和邻接表", "会手推 DFS 与 BFS 序列"],
                        "content": "## 核心抓手\n稠密图优先想邻接矩阵，稀疏图优先想邻接表。遍历序列受存储顺序影响，题目若给邻接表顺序要严格照做。",
                    },
                    {
                        "title": "最短路径、最小生成树与拓扑排序",
                        "priority": "A",
                        "minutes": 90,
                        "tags": ["Dijkstra", "Floyd", "Prim", "Kruskal", "拓扑排序"],
                        "goals": ["会选择 Dijkstra、Floyd 的适用场景", "能手推 Prim、Kruskal 和拓扑序"],
                        "content": "## 核心抓手\nDijkstra 适合非负权单源最短路径，Floyd 适合多源最短路径。最小生成树只针对连通无向图。",
                        "question": {
                            "stem": "Dijkstra 算法能否直接处理带负权边的图？",
                            "answer": "不能。",
                            "explanation": "负权边可能破坏已确定最短距离不再变化的贪心前提。",
                        },
                    },
                ],
            },
            {
                "title": "查找与排序",
                "summary": "二叉排序树、散列、B 树和内部排序常与复杂度混合考查。",
                "difficulty": "高",
                "topics": [
                    {
                        "title": "查找结构",
                        "priority": "A",
                        "minutes": 75,
                        "tags": ["二叉排序树", "平衡树", "散列", "B树"],
                        "goals": ["会计算平均查找长度", "理解散列冲突处理和 B 树性质"],
                        "content": "## 核心抓手\n查找题常把结构性质和平均查找长度放在一起。散列表先确认装填因子、冲突处理方法和探查序列。",
                    },
                    {
                        "title": "内部排序",
                        "priority": "A",
                        "minutes": 90,
                        "tags": ["排序", "稳定性", "复杂度"],
                        "goals": ["记住常见排序的时间、空间和稳定性", "能手推快速排序、堆排序和归并排序"],
                        "content": "## 核心抓手\n排序比较要从平均时间、最坏时间、辅助空间和稳定性四个维度同时看。手推题要严格按照题目给定的划分或建堆规则。",
                        "question": {
                            "stem": "直接插入排序是否稳定？",
                            "answer": "稳定。",
                            "explanation": "在相等元素不跨越移动的常规实现中，直接插入排序保持相等关键字的相对次序。",
                        },
                    },
                ],
            },
        ],
    },
    {
        "name": "计算机组成原理",
        "slug": "computer-organization",
        "icon": "CO",
        "color": "#0f766e",
        "exam_weight": "约 45 分",
        "description": "围绕数据表示、存储层次、指令系统、CPU 和 I/O 建立硬件执行视角。",
        "chapters": [
            {
                "title": "数据表示与运算",
                "summary": "补码、定点运算、浮点表示和校验码是计算题基础。",
                "difficulty": "中",
                "topics": [
                    {
                        "title": "定点数、补码与溢出",
                        "priority": "A",
                        "minutes": 75,
                        "tags": ["补码", "溢出", "ALU"],
                        "goals": ["能完成原码、反码、补码转换", "会判断补码加减运算溢出"],
                        "content": "## 核心抓手\n补码运算按模进行，符号位参与运算。溢出判断重点看同号相加结果变号、异号相减结果变号等条件。",
                        "question": {
                            "stem": "8 位补码能表示的有符号整数范围是多少？",
                            "answer": "-128 到 127。",
                            "explanation": "n 位补码范围为 -2^(n-1) 到 2^(n-1)-1。",
                        },
                    },
                    {
                        "title": "浮点数与数据校验",
                        "priority": "B",
                        "minutes": 65,
                        "tags": ["浮点数", "IEEE754", "校验码"],
                        "goals": ["理解阶码、尾数和规格化", "掌握奇偶校验、海明码和 CRC 的基本思想"],
                        "content": "## 核心抓手\n浮点题先拆符号、阶码、尾数，再处理规格化和舍入。校验码题重点看能发现几位错、能纠正几位错。",
                    },
                ],
            },
            {
                "title": "存储系统",
                "summary": "Cache、主存、虚拟存储和外存构成考试中的高频计算模块。",
                "difficulty": "高",
                "topics": [
                    {
                        "title": "Cache 映射与命中率",
                        "priority": "A",
                        "minutes": 90,
                        "tags": ["Cache", "映射", "命中率"],
                        "goals": ["会拆分主存地址字段", "能计算 Cache 命中率和平均访问时间"],
                        "content": "## 核心抓手\n直接映射、全相联和组相联的地址字段不同。平均访问时间通常由命中时间、失效率和缺失代价共同决定。",
                        "question": {
                            "stem": "Cache 平均访问时间常用哪三个量组合计算？",
                            "answer": "命中时间、缺失率和缺失代价。",
                            "explanation": "常见形式为 AMAT = hit time + miss rate × miss penalty。",
                        },
                    },
                    {
                        "title": "主存、虚拟存储与磁盘",
                        "priority": "A",
                        "minutes": 80,
                        "tags": ["主存", "虚拟存储", "页式管理", "磁盘"],
                        "goals": ["理解地址转换和 TLB", "会计算磁盘访问时间"],
                        "content": "## 核心抓手\n虚拟存储题把逻辑地址、页号、页内偏移、页表和 TLB 关系画清楚。磁盘时间通常由寻道、旋转延迟和传输时间组成。",
                    },
                ],
            },
            {
                "title": "指令系统",
                "summary": "指令格式、寻址方式和机器级执行流程串联软件与硬件。",
                "difficulty": "中",
                "topics": [
                    {
                        "title": "指令格式与寻址方式",
                        "priority": "A",
                        "minutes": 70,
                        "tags": ["指令格式", "寻址方式"],
                        "goals": ["会计算操作码和地址码位数", "能区分立即、直接、间接、寄存器等寻址方式"],
                        "content": "## 核心抓手\n指令长度、地址码个数和操作码扩展是常见组合。寻址方式题要分清操作数本身、操作数地址和寄存器编号。",
                    },
                    {
                        "title": "机器指令执行过程",
                        "priority": "B",
                        "minutes": 55,
                        "tags": ["取指", "译码", "执行"],
                        "goals": ["掌握取指周期中的寄存器变化", "理解 PC、IR、MAR、MDR 的作用"],
                        "content": "## 核心抓手\n取指通常围绕 PC、MAR、MDR、IR 的数据流展开。写微操作序列时先确认总线结构和控制信号。",
                    },
                ],
            },
            {
                "title": "中央处理器",
                "summary": "数据通路、控制器和流水线决定指令如何被实际执行。",
                "difficulty": "高",
                "topics": [
                    {
                        "title": "数据通路与控制器",
                        "priority": "A",
                        "minutes": 85,
                        "tags": ["数据通路", "控制器", "微程序"],
                        "goals": ["能根据指令写微操作", "理解硬布线控制和微程序控制的差异"],
                        "content": "## 核心抓手\n数据通路题先画数据从哪里来、到哪里去，再补控制信号。控制器题常比较速度、规整性和可扩展性。",
                    },
                    {
                        "title": "指令流水线",
                        "priority": "A",
                        "minutes": 75,
                        "tags": ["流水线", "冒险", "吞吐率"],
                        "goals": ["会计算流水线执行时间和加速比", "理解结构、数据、控制冒险"],
                        "content": "## 核心抓手\n流水线不是单条指令更快，而是多条指令重叠执行提高吞吐率。冒险处理要对应暂停、转发、预测等手段。",
                        "question": {
                            "stem": "五段流水线执行 n 条指令，理想情况下需要多少个时钟周期？",
                            "answer": "n + 4 个周期。",
                            "explanation": "第一条指令填满 5 段需要 5 个周期，之后每条指令每周期完成一条，总计 5 + (n - 1)。",
                        },
                    },
                ],
            },
            {
                "title": "总线与 I/O",
                "summary": "总线仲裁、中断、DMA 和 I/O 控制方式常与性能分析结合。",
                "difficulty": "中",
                "topics": [
                    {
                        "title": "总线结构与性能",
                        "priority": "B",
                        "minutes": 55,
                        "tags": ["总线", "带宽", "仲裁"],
                        "goals": ["会计算总线带宽", "理解集中式和分布式仲裁"],
                        "content": "## 核心抓手\n总线带宽题先确认一次传送的数据宽度和总线周期。仲裁题关注谁获得总线使用权以及优先级如何确定。",
                    },
                    {
                        "title": "中断与 DMA",
                        "priority": "A",
                        "minutes": 65,
                        "tags": ["中断", "DMA", "I/O"],
                        "goals": ["理解中断响应和处理流程", "区分程序查询、中断和 DMA"],
                        "content": "## 核心抓手\n中断适合事件驱动，DMA 适合大量数据块传输。比较 I/O 方式时从 CPU 参与程度和传输效率看。",
                    },
                ],
            },
        ],
    },
    {
        "name": "操作系统",
        "slug": "operating-system",
        "icon": "OS",
        "color": "#b45309",
        "exam_weight": "约 35 分",
        "description": "从进程、内存、文件和 I/O 四条线理解资源管理与并发控制。",
        "chapters": [
            {
                "title": "进程与线程",
                "summary": "进程状态、线程模型、调度和上下文切换构成并发基础。",
                "difficulty": "中",
                "topics": [
                    {
                        "title": "进程状态与线程",
                        "priority": "A",
                        "minutes": 60,
                        "tags": ["进程", "线程", "状态转换"],
                        "goals": ["掌握进程五状态模型", "理解进程与线程的资源和调度差异"],
                        "content": "## 核心抓手\n进程是资源分配单位，线程是调度基本单位。状态转换题要看事件触发：创建、调度、阻塞、唤醒和终止。",
                    },
                    {
                        "title": "处理机调度",
                        "priority": "A",
                        "minutes": 75,
                        "tags": ["FCFS", "SJF", "RR", "优先级调度"],
                        "goals": ["会手算周转时间和带权周转时间", "理解抢占式与非抢占式差异"],
                        "content": "## 核心抓手\n调度题先按时间轴画甘特图，再统计完成时间、周转时间和等待时间。RR 算法要注意时间片到期和新进程到达的先后规则。",
                        "question": {
                            "stem": "短作业优先调度的主要优点和潜在问题分别是什么？",
                            "answer": "优点是平均等待时间较短；问题是长作业可能长期等待。",
                            "explanation": "SJF 偏向短作业，因此整体平均指标好，但公平性不足。",
                        },
                    },
                ],
            },
            {
                "title": "同步、互斥与死锁",
                "summary": "信号量、管程、经典同步问题和死锁判断是大题常客。",
                "difficulty": "高",
                "topics": [
                    {
                        "title": "信号量与经典同步问题",
                        "priority": "A",
                        "minutes": 90,
                        "tags": ["PV 操作", "同步", "互斥"],
                        "goals": ["能用信号量描述互斥和前驱关系", "会分析生产者消费者、读者写者等问题"],
                        "content": "## 核心抓手\n互斥信号量通常初值为 1，资源计数信号量初值为资源数。同步问题先列约束，再把约束翻译成 P/V 操作。",
                        "question": {
                            "stem": "互斥信号量 mutex 的常见初值是多少？",
                            "answer": "1。",
                            "explanation": "初值为 1 表示临界区初始可用；进入前 P，离开后 V。",
                        },
                    },
                    {
                        "title": "死锁与银行家算法",
                        "priority": "A",
                        "minutes": 80,
                        "tags": ["死锁", "银行家算法", "安全序列"],
                        "goals": ["掌握死锁四个必要条件", "会判断系统安全状态"],
                        "content": "## 核心抓手\n死锁预防是破坏必要条件，死锁避免是在分配前判断安全性。银行家算法题的核心是找安全序列。",
                    },
                ],
            },
            {
                "title": "内存管理",
                "summary": "分页、分段、虚拟内存和页面置换算法是计算密集区。",
                "difficulty": "高",
                "topics": [
                    {
                        "title": "分页、分段与地址转换",
                        "priority": "A",
                        "minutes": 85,
                        "tags": ["分页", "分段", "地址转换", "TLB"],
                        "goals": ["会拆分页号和页内偏移", "理解页表、快表和多级页表"],
                        "content": "## 核心抓手\n地址转换题先由页面大小确定偏移位数，再拆页号。TLB 命中时可跳过访问页表，缺页时还要进入缺页处理。",
                    },
                    {
                        "title": "虚拟内存与页面置换",
                        "priority": "A",
                        "minutes": 80,
                        "tags": ["虚拟内存", "OPT", "FIFO", "LRU", "Clock"],
                        "goals": ["会手推页面置换过程", "理解缺页率和 Belady 异常"],
                        "content": "## 核心抓手\n置换题一定逐步维护内存块状态。FIFO 可能出现 Belady 异常，LRU 需要依据最近使用时间。",
                        "question": {
                            "stem": "哪种常见页面置换算法可能出现 Belady 异常？",
                            "answer": "FIFO。",
                            "explanation": "FIFO 不满足栈性质，页框数增加时缺页次数反而可能增加。",
                        },
                    },
                ],
            },
            {
                "title": "文件系统",
                "summary": "文件逻辑结构、目录、外存分配和空闲空间管理需要结合磁盘结构理解。",
                "difficulty": "中",
                "topics": [
                    {
                        "title": "文件组织与目录",
                        "priority": "B",
                        "minutes": 55,
                        "tags": ["文件", "目录", "FCB", "索引节点"],
                        "goals": ["区分逻辑结构和物理结构", "理解目录项与索引节点分离的意义"],
                        "content": "## 核心抓手\n文件系统题常考目录检索和外存块定位。目录项保存名称映射，索引节点保存文件元数据和块地址。",
                    },
                    {
                        "title": "外存分配与空闲空间管理",
                        "priority": "B",
                        "minutes": 60,
                        "tags": ["连续分配", "链接分配", "索引分配", "位示图"],
                        "goals": ["会比较三种外存分配方式", "理解位示图和成组链接法"],
                        "content": "## 核心抓手\n连续分配访问快但扩展难，链接分配扩展方便但随机访问差，索引分配折中但需要索引块开销。",
                    },
                ],
            },
            {
                "title": "I/O 管理",
                "summary": "I/O 层次、缓冲、磁盘调度和设备分配体现 OS 的资源管理职责。",
                "difficulty": "中",
                "topics": [
                    {
                        "title": "I/O 控制与缓冲",
                        "priority": "B",
                        "minutes": 50,
                        "tags": ["I/O", "缓冲", "设备管理"],
                        "goals": ["理解 I/O 软件层次", "区分单缓冲、双缓冲和循环缓冲"],
                        "content": "## 核心抓手\n缓冲的目标是协调速度差异、减少中断频率并提高并行度。题目给出处理和传输时间时，先画流水关系。",
                    },
                    {
                        "title": "磁盘调度算法",
                        "priority": "B",
                        "minutes": 55,
                        "tags": ["FCFS", "SSTF", "SCAN", "CSCAN"],
                        "goals": ["会手推磁头移动序列", "理解不同算法的公平性和寻道距离"],
                        "content": "## 核心抓手\n磁盘调度题要先确认当前磁头位置和移动方向。SCAN 像电梯一样沿方向处理请求，到边界或最远请求后再折返。",
                    },
                ],
            },
        ],
    },
    {
        "name": "计算机网络",
        "slug": "computer-network",
        "icon": "CN",
        "color": "#7c3aed",
        "exam_weight": "约 25 分",
        "description": "按层次模型掌握协议功能、地址、转发、可靠传输和常见应用协议。",
        "chapters": [
            {
                "title": "体系结构与物理层",
                "summary": "网络分层、性能指标和物理层编码调制是入门框架。",
                "difficulty": "低",
                "topics": [
                    {
                        "title": "网络体系结构与性能指标",
                        "priority": "A",
                        "minutes": 55,
                        "tags": ["OSI", "TCP/IP", "时延", "吞吐量"],
                        "goals": ["掌握 OSI 和 TCP/IP 分层", "会计算发送时延、传播时延和总时延"],
                        "content": "## 核心抓手\n分层题看每层服务对象和协议数据单元。性能题先区分发送时延和传播时延，避免把带宽和传播速度混为一谈。",
                        "question": {
                            "stem": "发送时延主要由哪两个量决定？",
                            "answer": "数据长度和发送速率。",
                            "explanation": "发送时延 = 数据长度 / 发送速率。",
                        },
                    },
                    {
                        "title": "物理层编码与传输介质",
                        "priority": "B",
                        "minutes": 45,
                        "tags": ["编码", "调制", "奈奎斯特", "香农"],
                        "goals": ["理解编码和调制区别", "会使用奈奎斯特和香农公式做基础计算"],
                        "content": "## 核心抓手\n奈奎斯特看理想低通信道的码元速率，香农公式把信噪比纳入最大传输速率估计。",
                    },
                ],
            },
            {
                "title": "数据链路层",
                "summary": "差错控制、流量控制、介质访问控制和以太网是重点。",
                "difficulty": "中",
                "topics": [
                    {
                        "title": "差错控制与滑动窗口",
                        "priority": "A",
                        "minutes": 75,
                        "tags": ["CRC", "停等协议", "GBN", "SR"],
                        "goals": ["理解检错与纠错", "会比较停等、后退 N 帧和选择重传"],
                        "content": "## 核心抓手\n滑动窗口题先明确发送窗口、接收窗口和序号空间。GBN 接收窗口通常为 1，SR 需要缓存乱序帧。",
                    },
                    {
                        "title": "以太网、交换与 VLAN",
                        "priority": "B",
                        "minutes": 60,
                        "tags": ["以太网", "CSMA/CD", "交换机", "VLAN"],
                        "goals": ["理解 MAC 地址和帧格式", "会分析交换机自学习和转发表"],
                        "content": "## 核心抓手\n交换机根据源地址学习端口，根据目的地址转发或泛洪。VLAN 用来划分广播域。",
                    },
                ],
            },
            {
                "title": "网络层",
                "summary": "IP 地址、子网划分、路由选择和 ICMP/ARP 是网络层核心。",
                "difficulty": "高",
                "topics": [
                    {
                        "title": "IP 地址、子网与 CIDR",
                        "priority": "A",
                        "minutes": 90,
                        "tags": ["IPv4", "子网划分", "CIDR"],
                        "goals": ["会计算网络号、广播地址和可用主机数", "理解最长前缀匹配"],
                        "content": "## 核心抓手\n子网题先把掩码转成前缀长度，确定网络位和主机位。路由转发题按最长前缀匹配选择下一跳。",
                        "question": {
                            "stem": "IPv4 /24 网络通常有多少个可用主机地址？",
                            "answer": "254 个。",
                            "explanation": "主机位 8 位共有 256 个地址，通常去掉网络地址和广播地址。",
                        },
                    },
                    {
                        "title": "路由协议与网络层辅助协议",
                        "priority": "A",
                        "minutes": 75,
                        "tags": ["RIP", "OSPF", "BGP", "ARP", "ICMP"],
                        "goals": ["区分距离向量和链路状态", "理解 ARP 和 ICMP 的使用场景"],
                        "content": "## 核心抓手\nRIP 基于距离向量，OSPF 基于链路状态，BGP 面向自治系统之间的路径选择。ARP 用 IP 找 MAC，ICMP 常用于差错报告和诊断。",
                    },
                ],
            },
            {
                "title": "传输层",
                "summary": "UDP/TCP、可靠传输、流量控制和拥塞控制是高频综合题。",
                "difficulty": "高",
                "topics": [
                    {
                        "title": "UDP、TCP 与可靠传输",
                        "priority": "A",
                        "minutes": 85,
                        "tags": ["UDP", "TCP", "三次握手", "可靠传输"],
                        "goals": ["掌握 TCP 连接建立和释放", "理解序号、确认号和重传机制"],
                        "content": "## 核心抓手\nTCP 面向连接、可靠、字节流；UDP 无连接、尽力交付、报文导向。序号题要看字节编号而不是报文编号。",
                    },
                    {
                        "title": "流量控制与拥塞控制",
                        "priority": "A",
                        "minutes": 80,
                        "tags": ["滑动窗口", "慢开始", "拥塞避免", "快重传"],
                        "goals": ["区分接收窗口和拥塞窗口", "会手推慢开始与拥塞避免过程"],
                        "content": "## 核心抓手\n流量控制保护接收方，拥塞控制保护网络。实际发送窗口通常取接收窗口和拥塞窗口的较小值。",
                        "question": {
                            "stem": "TCP 发送窗口通常受哪两个窗口共同限制？",
                            "answer": "接收窗口和拥塞窗口。",
                            "explanation": "发送方可发送但未确认的数据量一般不超过二者较小值。",
                        },
                    },
                ],
            },
            {
                "title": "应用层",
                "summary": "DNS、HTTP、邮件和文件传输协议考查协议流程与端口概念。",
                "difficulty": "中",
                "topics": [
                    {
                        "title": "DNS 与 HTTP",
                        "priority": "A",
                        "minutes": 65,
                        "tags": ["DNS", "HTTP", "缓存", "状态码"],
                        "goals": ["理解递归查询和迭代查询", "掌握 HTTP 请求响应基本结构"],
                        "content": "## 核心抓手\nDNS 题常问查询流程和缓存。HTTP 题看无状态、连接管理、状态码和缓存字段。",
                    },
                    {
                        "title": "邮件、FTP 与常见应用协议",
                        "priority": "B",
                        "minutes": 45,
                        "tags": ["SMTP", "POP3", "IMAP", "FTP"],
                        "goals": ["区分邮件发送和读取协议", "理解 FTP 控制连接和数据连接"],
                        "content": "## 核心抓手\nSMTP 用于发送邮件，POP3/IMAP 用于读取邮件。FTP 使用控制连接传命令，数据连接传文件数据。",
                    },
                ],
            },
        ],
    },
]


def seed_default_content(conn: sqlite3.Connection) -> None:
    existing = conn.execute("SELECT COUNT(*) FROM subjects").fetchone()[0]
    if existing:
        return

    for subject_index, subject in enumerate(COURSE_SEED, start=1):
        subject_cursor = conn.execute(
            """
            INSERT INTO subjects
                (name, slug, icon, color, exam_weight, description, sort_order)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                subject["name"],
                subject["slug"],
                subject["icon"],
                subject["color"],
                subject["exam_weight"],
                subject["description"],
                subject_index,
            ),
        )
        subject_id = subject_cursor.lastrowid

        for chapter_index, chapter in enumerate(subject["chapters"], start=1):
            chapter_cursor = conn.execute(
                """
                INSERT INTO chapters
                    (subject_id, title, summary, difficulty, sort_order)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    subject_id,
                    chapter["title"],
                    chapter["summary"],
                    chapter["difficulty"],
                    chapter_index,
                ),
            )
            chapter_id = chapter_cursor.lastrowid

            for topic_index, topic in enumerate(chapter["topics"], start=1):
                topic_cursor = conn.execute(
                    """
                    INSERT INTO topics
                        (chapter_id, title, content_md, goals_json, tags_json,
                         wangdao_refs, priority, estimated_minutes, sort_order)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        chapter_id,
                        topic["title"],
                        topic["content"],
                        json_dump(topic["goals"]),
                        json_dump(topic["tags"]),
                        "自填：王道对应章节 / 页码 / 例题编号",
                        topic["priority"],
                        topic["minutes"],
                        topic_index,
                    ),
                )
                topic_id = topic_cursor.lastrowid

                conn.execute(
                    """
                    INSERT INTO resources
                        (topic_id, title, url, kind, note, sort_order)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        topic_id,
                        "个人笔记入口",
                        "",
                        "note",
                        "可在维护后台替换为自己的飞书、Notion、语雀或 Markdown 链接。",
                        1,
                    ),
                )

                question = topic.get("question")
                if question:
                    conn.execute(
                        """
                        INSERT INTO questions
                            (topic_id, stem, answer, explanation, difficulty, tags_json, sort_order)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            topic_id,
                            question["stem"],
                            question["answer"],
                            question["explanation"],
                            "中",
                            json_dump(topic["tags"]),
                            1,
                        ),
                    )


def seed_lab_resources(conn: sqlite3.Connection) -> None:
    """补充四科实验链接，已存在的同 URL 资源不重复插入。"""
    links = [
        ("data-structure", chapter, topic, title, anchor, index)
        for chapter, topic, labs in LABS_BY_TOPIC
        for index, (title, anchor) in enumerate(labs, start=2)
    ]
    links.extend(
        (slug, None, topic, title, anchor, 2)
        for slug, labs in SYSTEM_LABS.items()
        for topic, title, anchor in labs
    )
    conn.executemany(
        """
        INSERT INTO resources (topic_id, title, url, kind, note, sort_order)
        SELECT t.id, :title, :url, 'link', '结构实验室：结合课程视频，单步查看过程。', :sort_order
        FROM topics t
        JOIN chapters c ON c.id = t.chapter_id
        JOIN subjects s ON s.id = c.subject_id
        WHERE s.slug = :slug AND (:chapter IS NULL OR c.title = :chapter) AND t.title = :topic
          AND NOT EXISTS (
              SELECT 1 FROM resources r WHERE r.topic_id = t.id AND r.url = :url
          )
        """,
        (
            {"slug": slug, "chapter": chapter, "topic": topic, "title": title, "url": f"{LAB_URL}#{anchor}", "sort_order": index}
            for slug, chapter, topic, title, anchor, index in links
        ),
    )


def seed_study_questions(conn: sqlite3.Connection) -> None:
    """把考点练习补到题库，不覆盖已有练习或手工修订。"""
    path = Path(__file__).resolve().parents[2] / "study-questions.json"
    questions = json.loads(path.read_text(encoding="utf-8"))
    for subject in COURSE_SEED:
        slug = subject["slug"]
        for chapter_index, chapter in enumerate(subject["chapters"], 1):
            for topic_index, topic in enumerate(chapter["topics"], 1):
                key = f"{slug}-{chapter_index}-{topic_index}"
                for index, (stem, options, explanation) in enumerate(questions.get(key, []), 1):
                    answer_at = (chapter_index + topic_index + index) % len(options)
                    presented = list(options)
                    presented[0], presented[answer_at] = presented[answer_at], presented[0]
                    conn.execute(
                        """
                        INSERT INTO questions (topic_id, type, stem, options_json, answer, explanation, tags_json, source, sort_order)
                        SELECT t.id, 'single_choice', :stem, :options, :answer, :explanation, t.tags_json, :source, :sort_order
                        FROM topics t
                        JOIN chapters c ON c.id = t.chapter_id
                        JOIN subjects s ON s.id = c.subject_id
                        WHERE s.slug = :slug AND c.title = :chapter AND t.title = :topic
                          AND NOT EXISTS (
                              SELECT 1 FROM questions q WHERE q.topic_id = t.id AND q.source = :source
                          )
                        """,
                        {
                            "slug": slug, "chapter": chapter["title"], "topic": topic["title"],
                            "stem": stem, "options": json_dump(presented), "answer": options[0], "explanation": explanation,
                            "source": f"tells-408-practice/{key}-{index}", "sort_order": index + 1,
                        },
                    )

