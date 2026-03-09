# 1. 使用规则

1. 必须是成员函数或扩展函数
2. 必须只有一个参数
3. 参数不能是可变参数(**vararg**)
4. 参数不能用默认值
5. 不能是**operator**函数(中缀本身不是操作符重载)

# 2. 示例

```kotlin
// 1. 扩展函数
// 为Int定义中缀扩展函数
infix fun Int.pow(exponent: Int): Int {
    return Math.pow(this.toDouble(), exponent.toDouble()).toInt()
}
// 使用
val result = 2 pow 3 // 等价于 2.pow(3)

// 2. 成员函数
class Person(val name: String) {
    infix fun marriedTo(spouse: String) {
        println("$name 与 $spouse 结婚了")
    }
}

val john = Person("John")
john marriedTo "Jane"  // 输出: John 与 Jane 结婚了
```

```kotlin
// 标准库中，常见的扩展函数

// 1. 集合操作
// to：创建 Pair
val pair = "key" to "value"           // 等价于 Pair("key", "value")
val map = mapOf("a" to 1, "b" to 2)   // 创建 Map

// until：创建半开区间
val range1 = 1 until 10               // 1..9
val range2 = 'a' until 'z'           // 'a'..'y'

// step：区间步长
val stepped = 1..10 step 2            // [1, 3, 5, 7, 9]

// 2. 位运算
infix fun Int.shl(bitCount: Int): Int  // 左移
infix fun Int.shr(bitCount: Int): Int  // 右移
infix fun Int.and(other: Int): Int     // 按位与
infix fun Int.or(other: Int): Int      // 按位或
infix fun Int.xor(other: Int): Int     // 按位异或

val result = 5 shl 2  // 20 (5左移2位)


// 3. 其它常用操作

// downTo：创建降序区间
val descending = 10 downTo 1          // 10..1

// zip：合并两个集合
val names = listOf("Alice", "Bob")
val ages = listOf(25, 30)
val zipped = names zip ages           // [("Alice", 25), ("Bob", 30)]

```





