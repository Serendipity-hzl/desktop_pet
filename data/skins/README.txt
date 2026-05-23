自定义宠物皮肤说明
==================

将你的宠物图片放入此目录下的子文件夹（如 custom/），
然后通过代码调用: pet.set_skin("data/skins/custom")

## 文件命名约定

每个图片命名为: <状态>_<方向>.png

状态名 (state):
  idle   - 待机
  walk   - 行走
  happy  - 开心
  sad    - 难过
  angry  - 生气
  sleep  - 睡觉
  eat    - 进食

方向名 (direction):
  down  - 向下
  up    - 向上
  left  - 向左
  right - 向右

## 示例

  data/skins/custom/
    idle_down.png      # 向下待机
    idle_up.png        # 向上待机
    idle_left.png      # 向左待机
    idle_right.png     # 向右待机
    walk_down.png      # 向下行走
    walk_up.png        # 向上行走
    walk_left.png      # 向左行走
    walk_right.png     # 向右行走
    happy_down.png     # 向下开心
    ...（可按需只提供部分图片）

## 注意事项

- 建议图片尺寸为 128x128 像素
- 支持 PNG 格式（透明背景最佳）
- 不需要提供全部 28 张（7状态 × 4方向），
  缺失的状态会自动回退使用默认占位精灵
