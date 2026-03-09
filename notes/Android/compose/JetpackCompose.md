# 1. JetpackCompose与传统View之间的区别
![[Pasted image 20260304110901.png|800]]

# 2. 命令式UI与声明式UI

> 命令式UI用命令的方式告诉计算机如何去做事情（How to do),计算机通过执行命令达到结果
> 声纹式UI直接告诉计算机用户想要的结果(What to do), 计算机自己去想该怎么做


> [!NOTE] 
> DataBinding也是一种声明式UI框架，但是和JetpackCompose还是有区别:
> 1. DataBinding依赖XML, 需要跨语言开发
> 2. JetpackCompose只依赖单一语言(kotlin), 避免了因为语言间的交互带来的性能开销及安全问题



> [!NOTE] 
> **唯一状态** 正是 **单一数据源** 思想的体现， 这也是 **声明式UI** 的重要特点

# 3. JetpackCompose API的的设计原则

## 1. 原则一: 一切皆为函数

![[Pasted image 20260304113123.png|600]]


> [!NOTE] 
> 视图树一旦生成便不可随意改变， 视图的刷新依靠Composable函数的反复执行来实现



> [!NOTE]
> **Composable函数** 只能在 **Composable函数** 中调用， 这些是在编译期保证的



> [!NOTE] 
> 在Compose的世界中，一切组件都是函数，由于没有类的概念，因此不会有任何继承的层次结构，所有组件都是顶层函数，可以在DSL中直接调用。视图构建由传统的实例构建过渡到如今的函数构建，开发者需要适应在心智上的转变，这也是我们学习中最需要关注的地方

## 2. 原则二: 组合优于继承

![[Pasted image 20260304113530.png|600]]

## 3. 原则三: 单一数据源

# 4. 作用域限定Modifier修饰符

## 1. @LayoutScopeMarker 

> 对于添加了此注解的Receiver，在其作用域中默认只能调用作用域提供的方法。像跨级调用外层作用域的方法时，必须通过显式指明Receiver具体类型


> [!NOTE]
> **@LayoutScopeMarker** 的能力来自 **@DslMarker**, 这是Kotlin专门为DSL场景提供的元注解。经过@DslMarker定义的注解，在DSL中使用时可以规避跨级访问


# 5. Modifier

## 1. Modifier接口实现

![[Pasted image 20260304145957.png|600]]


> [!NOTE] 
> 1. Modifier的伴生对象(**CompanionObject**)是链式调用的起点
> 2. **CombinedModifier** 用于连接Modifier链中每个Modifier对象
> 3. **Modifier.Element** 代表具体的修饰符，当我们使用Modifier.xxx()时，内部实际上会创建一个Modifier实例，以size为例， 其内部会创建一个SizeModifier实例
>    ![[Pasted image 20260304150703.png]]
>    


## 2. Modifier的种类

![[Pasted image 20260304150741.png|600]]


## 3. Modifier链的构建

![[Pasted image 20260304150832.png|600]]

> ==CombinedModifier==连接的两个Modifier分别存储在==outer==与==inner==中，从CombinedModifier的数据结构可以联想到，Compose对Modifier的遍历，就像==剥洋葱一样从外(outer)到内(inner)一层层访问==。需要注意的是，outer与inner作为private属性不能被外部直接访问，Modifier专门提供了foldOut()与foldIn()用来遍历Modifier链


示例

![[Pasted image 20260304151306.png|400]]

其对应的Modifier链如下图所示：

![[Pasted image 20260304151158.png|600]]


## 4. Modifier链的遍历

Compose在绘制UI时，会遍历Modifier链获取配置信息， Compose使用foldOut()和foldIn()遍历Modifier链， 就像Kotlin集合中的fold函数一样，链上的所有节点被 “折叠” 成一个结果后，传入视图树用于渲染：

![[Pasted image 20260304151620.png|600]]

> 1. ==foldIn==与==foldOut==两个方法相同
> 2. ==initial==是折叠计算的初始值
> 3. ==operation==是具体的计算方法
> 4. ==Element==参数表示当前遍历到的Modifier对象
> 5. 返回值也是R类型，表示本轮计算的结果，会作为下一轮R类型参数传入

> [!warning]
> 1. foldIn(): 从外向内遍历
> 2. foldOut(): 从内向外遍历

示例：

![[Pasted image 20260304152835.png|600]]

#foldIn 是 ==正向遍历==：SizeModifier -> Background -> PaddingModifier -> ComposedModifier
#foldOut 是 ==反向遍历==: ComposedModifier->PaddingModifier-> Background-> SizeModifier

# 6. 常用组件

> [!note]
> ==Composable组件都是函数，所有的配置来自参数传递，通过参数列表就可以了解组件的所有功能==

## 1. 文字组件

![[Pasted image 20260304154027.png|600]]

示例：

![[Pasted image 20260304154134.png|600]]

![[Pasted image 20260304154209.png|600]]

最终效果：

![[Pasted image 20260304154251.png|300]]

### 1. 支持多样式文字组件(富文本)(AnnotatedString)

> ==AnnotatedString== 是一个数据类，除了文本值，它还包含了一个 ==SpanStyle== 和 ==ParagraphStyle== 的Range列表。SpanStyle用于描述在文本中子串的文字样式，ParagraphStyle则用于描述文本中子串的段落样式，Range确定子串的范围


![[Pasted image 20260304155356.png|400]]

使用buildAnnotatedString{...}，以DSL的方式构建一个AnnotatedString

![[Pasted image 20260304155445.png|500]]

最终效果： 

![[Pasted image 20260304155524.png|300]]

> [!important]
> ==SpanStyle== 继承了 ==TextStyle== 中关于文字样式相关的字段，而 ==ParagraphStyle== 继承了 TextStyle中控制段落的样式，例如==textAlign==、==lineHeight==等。某种意义上说SpanStyle与ParagraphStyle分拆了TextStyle，可以对子串分别进行文字以及段落样式的设置


> [!important]
> SpanStyle或ParagraphStyle中的设置优先于整个TextStyle中的同名属性设置


### 2. 可选中文字(==SelectionContainer==)的文字组件

> [!important]
> Text自身默认是不能被长按选择的，否则在Button中使用时，又会出现第1章那种“可粘贴的Button”的例子,
> 可见Compose在组件设计上，将 #关注点分离 的原则发挥到了极致


### 3. 带输入框的文字组件(TextField)

![[Pasted image 20260304161329.png|500]]


![[Pasted image 20260304161348.png|300]]

### 4. 带边框样式的输入组件(OutlinedTextField)

![[Pasted image 20260304161644.png|400]]

### 5. 可定制样式的文本组件(BasicTextField)

> [!important]
> 与 ==TextField== 和 ==OutlinedTextField== 不同的是，==BasicTextField== 有更多的自定义效果， 而前两个是根据Material Design准则设计的，无法修改输入框的高度，如果尝试修改高度，会看到输入区域被截断，影响正常输入

![[Pasted image 20260304162137.png|500]]


> [!note]
> BasicTextField的参数和TextField有很多共同的地方，而我们自定义的关键在于最后一个参数 ==decorationBox==。decorationBox是一个Composable，它回调了一个innerTextField函数给我们。innerTextField是框架定义好给我们使用的东西，它就是文字输入的入口

示例：

![[Pasted image 20260304162355.png|500]]

最终效果

![[Pasted image 20260304162435.png|300]]


## 2. 图片组件

### 1. 小图标组件(Icon)

![[Pasted image 20260304164341.png|400]]

加载resourceid资源：

![[Pasted image 20260304164428.png|400]]

示例：

![[Pasted image 20260304164519.png|400]]

Icon的五种风格类型

![[Pasted image 20260304164650.png|400]]


### 2. 图片组件(Image)

![[Pasted image 20260304164746.png|400]]

![[Pasted image 20260304164817.png|400]]


![[Pasted image 20260304164841.png|400]]

## 3. 按钮组件



> [!attention] 按钮交互状态(按下\\焦点\\拖动等)监听与设置
> Button有一个参数 ==interactionSource==，它是一个可以监听组件状态的事件源，通过它我们可以根据组件状态设置不同的样式

> [!important]
> 1. interactionSource.collectIsPressedAsState()判断是否按下状态
> 2. interactionSource.collectIsFocusedAsState()判断是否获取焦点的状态
> 3. interactionSource.collectIsDraggedAsState()判断是否拖动

### 1. 普通按钮(Button)

![[Pasted image 20260304164915.png|400]]

---

示例一

![[Snipaste_2026-03-04_16-52-29.png|400]]

效果一

![[Pasted image 20260304165253.png|200]]

---

示例2

![[Pasted image 20260304165350.png|400]]

效果二

![[Pasted image 20260304165409.png|200]]


示例：

![[Pasted image 20260304165811.png|500]]

### 2. 图标按钮(IconButton)

示例

![[Pasted image 20260304170045.png|400]]

效果(点击前后的效果)

![[Pasted image 20260304170112.png|500]]

### 3. 悬浮按钮(FloatingActionButton)

示例

![[Pasted image 20260304170238.png|400]]

效果

![[Pasted image 20260304170258.png|500]]

### 4. 可扩展的悬浮按钮(ExtendedFloatingActionButton)

示例

![[Pasted image 20260304170709.png|400]]

效果

![[Pasted image 20260304170727.png|400]]


## 4. 复选框(CheckBox)

![[Pasted image 20260304170833.png|400]]


---

示例

![[Pasted image 20260304171150.png|400]]

效果

![[Pasted image 20260304171214.png|400]]


## 5. 三态选择框(TriStateCheckbox)

示例

![[Pasted image 20260304195553.png|400]]

效果

![[Pasted image 20260304195622.png|80]]

> [!note]
> 在子复选框全选中时，==TriCheckBox== 显示已完成的状态，而如果只有部分复选框选中时，==TriCheckBox== 则显示不确定的状态，当我们在这个时候单击它，则会将剩余没有选中的复选框设置为选中状态

## 6. 单选框(Switch)

![[Pasted image 20260304200030.png|400]]

示例

![[Pasted image 20260304200051.png|400]]

效果

![[Pasted image 20260304200127.png|60]]


## 7. 滑竿(Slider)

支持参数

![[Pasted image 20260304200242.png|400]]


示例

![[Pasted image 20260304200318.png|400]]

效果

![[Pasted image 20260304200342.png|400]]

## 8. 对话框(Dialog)

支持参数

![[Pasted image 20260304210835.png|400]]

> [!important]
> 1. ==content== : 允许我们通过传入自己的Composable组件来描述Dialog页面
> 2. ==properties== : 定制对话框特有的行为
>    
>    ![[Pasted image 20260304211426.png|400]]
>    
>    


> [!important]
> Compose的对话框不像传统视图的对话框那样通过show()、dismiss()等命令式的方式显隐，它像不同的Composable组件一样，==显示与否要看是否在重组中被执行, 它的显示与否要依赖状态控制==。


> [!important]
> Dialog与普通Composable组件不同在于底层需要==依赖独立的Window==进行显示

示例

![[Pasted image 20260304211850.png|600]]


## 9. 警告对话框(AlertDialog)

> ==AlertDialog== 组件是 ==Dialog== 组件的更高级别的封装，同时遵守 ==Material Design== 设计标准，已经帮我们定位好了 ==标题==， ==内容文本==，==按钮组== 的位置。

![[Pasted image 20260304212554.png|600]]

效果

![[Pasted image 20260304212706.png|300]]

## 10. 进度条(CircularProgressIndicator和LinearProgressIndicator)

### 1. 圆形进度条

示例
![[Pasted image 20260304213044.png|600]]

效果

![[Pasted image 20260304213236.png|100]]

# 7. 常用布局组件

## 1. [[Column]]
## 2. [[Row]]
## 3. 帧布局
### [[Box]]
### [[Surface]]
