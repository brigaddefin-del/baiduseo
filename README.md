
### 项目打包命令

#### 调试模式打包

```
pyinstaller -F --add-data assets:assets -n BaiduSpider.exe -i assets/app.ico main.py
```

#### 生产模式打包

```
pyinstaller -w -F --add-data assets:assets -n BaiduSpider.exe -i assets/app.ico main.py
```