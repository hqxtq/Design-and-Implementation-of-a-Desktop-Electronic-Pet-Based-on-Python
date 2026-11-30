把图片放进来就能替换主界面上的默认图案（放进来后重开桌宠生效）。

文件名必须是下面这些，扩展名支持 .png / .webp / .jpg / .jpeg / .bmp / .gif，
建议用透明背景的 PNG。

icons/            动作按钮的图标（会被缩放到 30x30 居中显示）
    feed.png        喂食
    play.png        游玩
    work.png        工作
    rest.png        休息
    bathe.png       洗澡
    gift.png        送礼

accessories/      装扮图案（按宠物宽度的 30% 缩放）
    bow.png         蝴蝶结
    ribbon.png      星星缎带
    hat.png         小帽子
    glasses.png     圆眼镜
    crown.png       小皇冠
    scarf.png       条纹围巾

background/       主界面底图（铺满整个窗口，建议和主界面同比例）
    panel.png       主界面背景

技巧：
  * 不想替换某个图案，就不要建那个文件，程序会继续用默认的 emoji。
  * 同一个名字有多种格式时，按 png > webp > jpg > jpeg > bmp > gif 的顺序取第一个。
  * 想恢复默认，把文件删掉（或改名）即可，不用改代码。
