# tells-408
408学习小仓库

## 打开网页

[从 tells-408 GitHub Pages 打开 408 学习系统](https://telling890.github.io/tells-408/)，页面会自动进入[统一复习系统](https://telling890.github.io/structure-lab/)。四科共 40 个考点、84 道选择题、32 道计算题、16 道综合题、14 道原有自测题和 69 个互动实验。

[打开四科练习](https://telling890.github.io/structure-lab/#practice)，也可从任一考点进入对应题组。系统提供判题解析、记录和错题重做。

[打开模拟卷](https://telling890.github.io/structure-lab/#mock)。两套原创卷均为 40 道单选加 7 道综合题，150 分，默认计时 180 分钟。客观部分自动评分，书写部分按评分点自评。

考点、学习目标与原有自测题来自 `try/app/seed.py`。原创选择题在 `study-questions.json`，计算题、综合题和组卷定义在 `study-written.json`，均按考点编号关联。

## 数据结构合集与实验

[打开完整目录](https://telling890.github.io/structure-lab/#collection)。目录收录蓝不过海呀的 69 个分集，按线性表、树、图、查找、排序、常见题型分组，每集链接到原视频和对应实验。站点有 39 个数据结构实验和 30 个其余三科的实验。

四科考点的解题步骤、常见失分点与视频索引在 [study-guides.json](study-guides.json)，同步至 [408 复习网页](https://telling890.github.io/structure-lab/#review)。

| 复习主题 | 代表实验 |
| --- | --- |
| 线性表 | [链表的建立与编辑](https://telling890.github.io/structure-lab/#linked-edit) · [双向与循环链表](https://telling890.github.io/structure-lab/#list-links) |
| 树与二叉树 | [线索二叉树](https://telling890.github.io/structure-lab/#threaded-tree) · [树与森林](https://telling890.github.io/structure-lab/#forest) · [并查集](https://telling890.github.io/structure-lab/#union-find) |
| 图 | [图的存储](https://telling890.github.io/structure-lab/#graph-storage) · [最小生成树](https://telling890.github.io/structure-lab/#mst) · [最短路径](https://telling890.github.io/structure-lab/#shortest-path) · [拓扑排序](https://telling890.github.io/structure-lab/#topological) · [关键路径](https://telling890.github.io/structure-lab/#critical-path) |
| 查找 | [顺序与折半查找](https://telling890.github.io/structure-lab/#search) · [AVL 树](https://telling890.github.io/structure-lab/#avl) · [红黑树](https://telling890.github.io/structure-lab/#red-black) · [B 树](https://telling890.github.io/structure-lab/#b-tree) · [B+ 树](https://telling890.github.io/structure-lab/#b-plus) |
| 常见题型 | [表达式转换与求值](https://telling890.github.io/structure-lab/#expression) · [二叉树还原](https://telling890.github.io/structure-lab/#rebuild) |

## 排序可视化实验

对应「数据结构 → 查找与排序 → 内部排序」。打开 [结构实验室](https://telling890.github.io/structure-lab/)，输入一组数，用单步和回退对照手推过程。

| 实验 | 可以观察的步骤 |
| --- | --- |
| [直接插入排序](https://telling890.github.io/structure-lab/#insertion-sort) | 暂存、右移、插入 |
| [简单选择排序](https://telling890.github.io/structure-lab/#selection-sort) | 候选最小值、每轮交换 |
| [希尔排序](https://telling890.github.io/structure-lab/#shell-sort) | 增量分组、组内插入 |
| [基数排序](https://telling890.github.io/structure-lab/#radix-sort) | 从低位到高位分桶、按桶收集 |
| [冒泡排序](https://telling890.github.io/structure-lab/#sorting) | 相邻比较、交换、提前结束 |
| [快速排序](https://telling890.github.io/structure-lab/#quick-sort) | 选基准、分区、递归 |
| [归并排序](https://telling890.github.io/structure-lab/#merge-sort) | 二分、比较两段、写回 |
| [堆排序](https://telling890.github.io/structure-lab/#heap-sort) | 建大顶堆、取出堆顶、下沉 |
| [折半插入排序](https://telling890.github.io/structure-lab/#binary-insertion) | 折半确定插入位置、右移 |
| [双向冒泡排序](https://telling890.github.io/structure-lab/#cocktail-sort) | 双向扫描、两端就位 |
