import asyncio
import json
import os
import argparse
from codegen import generate_spider

# 配置文件路径
CONFIG_FILE = os.path.join(os.path.dirname(__file__), "spider_config.json")

def load_config():
    if not os.path.exists(CONFIG_FILE):
        return []
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_config(data):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

async def generate_from_config(source_id=None):
    """
    根据配置文件生成爬虫代码。
    如果指定了 source_id，则只生成那一个；否则生成所有配置中没有对应爬虫文件的。
    """
    config_list = load_config()
    if not config_list:
        print(f"配置文件 {CONFIG_FILE} 不存在或为空，请先添加配置。")
        return

    for item in config_list:
        current_id = item.get("source_id")
        if source_id is not None and current_id != source_id:
            continue
            
        url = item.get("url")
        sample_title = item.get("sample_title", "")
        sample_url = item.get("sample_url", "")
        
        spider_file = os.path.join(os.path.dirname(__file__), "other_sources", f"spider_{current_id}.py")
        
        if os.path.exists(spider_file) and source_id is None:
            print(f"爬虫 spider_{current_id}.py 已存在，跳过。")
            continue
            
        print(f"正在为 source_id={current_id} ({url}) 生成爬虫代码...")
        result = await generate_spider(
            url=url,
            article_title=sample_title,
            article_url=sample_url,
            source_id=current_id
        )
        
        if result.get("success"):
            print(f"✅ source_id={current_id} 爬虫代码生成并测试成功！")
        else:
            print(f"❌ source_id={current_id} 爬虫代码生成失败。")

def add_config(source_id, url, sample_title, sample_url):
    config_list = load_config()
    # 检查是否已存在
    for item in config_list:
        if item.get("source_id") == source_id:
            print(f"source_id={source_id} 已存在，正在更新配置...")
            item["url"] = url
            item["sample_title"] = sample_title
            item["sample_url"] = sample_url
            save_config(config_list)
            return
            
    # 新增
    config_list.append({
        "source_id": source_id,
        "url": url,
        "sample_title": sample_title,
        "sample_url": sample_url
    })
    save_config(config_list)
    print(f"已添加新配置：source_id={source_id}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="外网爬虫生成工具")
    subparsers = parser.add_subparsers(dest="command", help="子命令")

    # generate 命令
    parser_gen = subparsers.add_parser("generate", help="根据配置生成爬虫代码")
    parser_gen.add_argument("--id", type=int, help="指定要生成的 source_id（不指定则生成所有缺失的）")

    # add 命令
    parser_add = subparsers.add_parser("add", help="添加新的网站配置")
    parser_add.add_argument("--id", type=int, required=True, help="唯一标识ID")
    parser_add.add_argument("--url", type=str, required=True, help="目标网站列表页URL")
    parser_add.add_argument("--title", type=str, required=True, help="示例文章标题")
    parser_add.add_argument("--link", type=str, default="", help="示例文章链接(可选)")

    args = parser.parse_args()

    if args.command == "add":
        add_config(args.id, args.url, args.title, args.link)
        print("配置已保存。你可以运行 'python manage_spider.py generate --id {}' 来生成代码。".format(args.id))
    elif args.command == "generate":
        asyncio.run(generate_from_config(args.id))
    else:
        parser.print_help()
