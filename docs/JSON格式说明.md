# 测试用例生成规则 - JSON格式说明

## 一、JSON结构概览

```json
{
  "problemId": "题目ID",
  "solutionLanguage": "标准答案语言",
  "inputFormat": { ... },
  "testCaseRules": { ... },
  "outputValidation": { ... },  // 可选
  "executionConfig": { ... }    // 可选
}
```

## 二、字段详细说明

### 2.1 problemId（必填）

- **类型**: `string`
- **说明**: 题目的唯一标识符
- **示例**: `"10001"`

### 2.2 solutionLanguage（必填）

- **类型**: `string`
- **说明**: 标准答案程序的编程语言
- **可选值**: `"c"`, `"cpp"`, `"java"`, `"python"`
- **示例**: `"cpp"`

### 2.3 inputFormat（必填）

输入格式定义，描述题目的输入结构。

```json
{
  "type": "structured",  // 固定值
  "description": "输入描述（可选）",
  "variables": [ ... ],  // 变量定义数组
  "format": "格式化模板"
}
```

#### variables（变量定义数组）

每个变量是一个对象，支持以下类型：

**整数类型（integer）**

```json
{
  "name": "a",
  "type": "integer",
  "range": {
    "min": -1000000000,
    "max": 1000000000
  },
  "description": "变量说明（可选）"
}
```

**浮点数类型（float）**

```json
{
  "name": "x",
  "type": "float",
  "range": {
    "min": 0.0,
    "max": 100.0
  },
  "precision": 2,  // 可选，保留小数位数
  "description": "变量说明（可选）"
}
```

**字符串类型（string）**

```json
{
  "name": "s",
  "type": "string",
  "range": {
    "min": 1,      // 最小长度
    "max": 1000    // 最大长度
  },
  "charset": "lowercase",  // 可选：lowercase|uppercase|letters|alphanumeric|custom（letters=仅大小写字母a-zA-Z）
  "customChars": "abc...",  // charset为custom时使用
  "description": "变量说明（可选）"
}
```

**一维数组类型（array）**

```json
{
  "name": "arr",
  "type": "array",
  "elementType": "integer",  // 元素类型：integer|float
  "length": "n",  // 数组长度：固定数字如"10"，或变量名如"n"，或表达式如"n-1"
  "elementRange": {
    "min": 1,
    "max": 1000000
  },
  "description": "变量说明（可选）"
}
```

**二维数组类型（array2d）**

```json
{
  "name": "matrix",
  "type": "array2d",
  "rows": "n",  // 行数：固定数字或变量名
  "cols": "m",  // 列数：固定数字或变量名
  "elementType": "integer",
  "elementRange": {
    "min": 1,
    "max": 1000
  },
  "description": "变量说明（可选）"
}
```

#### format（格式化模板）

- 使用 `{变量名}` 作为占位符
- 数组默认用空格分隔：`{arr}` → `"1 2 3 4 5"`
- 数组换行分隔：`{arr:newline}` → `"1\n2\n3\n4\n5"`
- 使用 `\n` 表示换行

**示例：**

- `"{a} {b}"` → `"1 2"`
- `"{n}\n{arr}"` → `"5\n1 2 3 4 5"`
- `"{n} {m}\n{matrix}"` → 矩阵格式（每行空格分隔，行与行换行分隔）
