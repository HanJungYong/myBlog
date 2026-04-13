---
title: "Python으로 정적 블로그 만들기"
date: 2026-04-12
category: Tech
tags: [python, jinja2, blog, ssG]
description: "Jinja2와 python-markdown으로 나만의 정적 사이트 생성기를 만드는 방법을 알아봅니다."
draft: false
---

## 왜 직접 만들었나?

Jekyll, Hugo 같은 훌륭한 SSG가 있지만, 직접 만들면서 웹의 기초를 다시 한번 공부하고 싶었습니다.

## 핵심 로직

### 1. 프론트매터 파싱

```python
import yaml

def parse_frontmatter(raw: str):
    if raw.startswith("---"):
        parts = raw.split("---", 2)
        return yaml.safe_load(parts[1]), parts[2]
    return {}, raw
```

### 2. Jinja2 렌더링

```python
from jinja2 import Environment, FileSystemLoader

env = Environment(loader=FileSystemLoader("templates"))
tmpl = env.get_template("post.html")
html = tmpl.render(post=post_data)
```

## 결론

생각보다 어렵지 않습니다. 핵심만 구현하면 200줄 안에도 충분히 만들 수 있어요.
