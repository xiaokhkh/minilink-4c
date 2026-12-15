# MiniLink 4C · B4

面向 Mac mini 的自供电 USB 2.0 集线器。背面两个 USB-C 口分别连接主机和电源，正面四个 USB-C 口供手机或平板传输数据。这个原型用于验证从嘉立创 EDA 设计、外壳建模到打样询价的流程。

![同一台集线器的背面与正面，顶部留白，接口上方印有石墨灰小图标](docs/images/overview.png)

**设计验证阶段，尚未投产。** 已完成文件检查、标称装配干涉检查和在线试算。尚未验证实物装配、PD 协商、四机传输、过流保护及封闭温升。图片为 CAD 渲染。

[原理图 PDF](electronics/schematic.pdf) · [EDA 源工程](electronics/source) · [制板与贴片文件](fabrication) · [外壳与印刷](mechanical) · [打样与测试](docs/assembly.md) · [报价记录](docs/estimate.md)

## 六个接口

![上方为四口正面，下方为电脑和电源所在的背面](docs/images/panels.svg)

| 从外侧正视 | 位号 | 用途 |
| --- | --- | --- |
| 正面，短划从第一位移到第四位 | J6、J5、J4、J3 | 四路共用 480 Mbit/s 理论带宽。每口供电目标 5 V / 1.5 A |
| 背面，电脑图标 | J1 | 用 USB-C 数据线接 Mac，主机 VBUS 只用于检测 |
| 背面，插头图标 | J2 | 独立供电，按支持 20 V / 3 A 档位的 65 W USB PD 电源设计 |

四个设备口满载目标合计 30 W，另有集线器和电源转换损耗。本版运行需要外部 PD 电源。下行不支持 PD 快充、视频或 USB 3.x。

## 设计资料

| 目录 | 内容 |
| --- | --- |
| [electronics](electronics) | 嘉立创 EDA 专业版 4.1.128。可导入 [EPro2](electronics/MiniLink-4C-B4.epro2)，也可下载整个仓库后打开 source 目录里的 EPRJ3 文件。两种格式对应同一版设计 |
| [fabrication](fabrication) | 98 × 70 mm 四层板。Gerber、采购版 BOM 和 CPL 是一组，备料时使用这里的两张表 |
| [mechanical](mechanical) | 107.10 × 72.44 × 17.20 mm 外壳、上盖两面印刷稿、紧固件清单、PCBA 及装配预览模型 |
| [checks](checks) | 原理图、DRC、未连接、差分线长和几何检查记录 |
| [tools](tools) | 复核表格与网表，重新生成外壳、装配体和端口印刷文件 |

[前面板](docs/images/front.png) · [后面板](docs/images/rear.png) · [设备口细节](docs/images/devices.png) · [主机与电源口细节](docs/images/inputs.png) · [内部装配](docs/images/inside.png)

![B4 四层 PCB 实装效果预览](docs/images/pcb.png)

## 复核与重建

已用 Python 3.12 测试。仅复核电路和清单需要 openpyxl。重建机械件时再安装完整依赖。

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install openpyxl==3.1.5
python tools/verify.py

python -m pip install -r tools/requirements.txt
python tools/markings.py
python tools/case.py
```

- `verify.py` 比对两份网表、BOM、贴片坐标表中的位号和封装、备料清单及归档完整性。它读取已保存的 EDA 检查结果。修改电路后，应在 EDA 中重新运行 ERC 和 DRC 并重新导出生产文件。
- `markings.py` 在 `build/print/` 生成实印 SVG 和含定位辅助线的 DXF，检查闭合轮廓、边缘余量和图层设置。
- `case.py` 在 `build/case/` 生成上下壳 STEP、STL，读取 PCBA 模型检查干涉，并在 `build/` 导出装配 STEP。输出目录由 Git 忽略，保留原始交付文件。

复核脚本针对 B4 固定的位号数量、采购替换和报价快照。变更设计后需同步检查这些基准。
