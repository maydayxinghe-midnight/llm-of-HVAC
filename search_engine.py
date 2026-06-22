import requests
from bs4 import BeautifulSoup
import random
import time
import re
import urllib.parse
from models import SearchResult, SourceType


class SearchEngine:
    def __init__(self):
        self.user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15'
        ]

    def get_random_headers(self, referer=None):
        headers = {
            'User-Agent': random.choice(self.user_agents),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate',
            'DNT': '1',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Cache-Control': 'max-age=0'
        }
        if referer:
            headers['Referer'] = referer
        return headers

    def search(self, query: str, num_results: int = 30, engine: str = "auto"):
        all_results = []
        seen_urls = set()
        used_engines = []

        engines = []
        if engine == "auto":
            engines = [
                ("百度学术", self.search_baidu_scholar),
                ("百度", self.search_baidu),
                ("搜狗", self.search_sogou),
                ("Bing", self.search_bing),
                ("360搜索", self.search_360),
            ]
        elif engine == "百度":
            engines = [("百度", self.search_baidu)]
        elif engine == "搜狗":
            engines = [("搜狗", self.search_sogou)]
        elif engine == "Bing":
            engines = [("Bing", self.search_bing)]
        elif engine == "360搜索":
            engines = [("360搜索", self.search_360)]


        for name, search_func in engines:
            try:
                search_results = search_func(query, num_results)
                if search_results:
                    for result in search_results:
                        if result.url not in seen_urls:
                            seen_urls.add(result.url)
                            all_results.append(result)
                    used_engines.append(name)
            except Exception as e:
                print(f"{name}搜索失败: {str(e)}")
                continue

        used_engine = ", ".join(used_engines) if used_engines else "未知"

        return all_results, used_engine

    def search_baidu_scholar(self, query: str, num_results: int = 30):
        url = f"https://xueshu.baidu.com/s?wd={urllib.parse.quote(query)}"
        headers = self.get_random_headers()
        headers['Referer'] = 'https://xueshu.baidu.com/'

        try:
            response = requests.get(url, headers=headers, timeout=15)
            response.raise_for_status()

            response.encoding = 'utf-8'
            soup = BeautifulSoup(response.text, 'html.parser')

            results = []
            search_items = soup.find_all('div', class_='result')

            for item in search_items:
                try:
                    title_elem = item.find('h3')
                    link_elem = title_elem.find('a') if title_elem else None

                    if link_elem and 'href' in link_elem.attrs:
                        url = 'https://xueshu.baidu.com' + link_elem['href'] if not link_elem['href'].startswith('http') else link_elem['href']
                        title = link_elem.get_text(strip=True)

                        snippet_elem = item.find('div', class_='abstract')
                        snippet = snippet_elem.get_text(strip=True) if snippet_elem else ""

                        result = SearchResult(
                            title=title,
                            url=url,
                            snippet=snippet[:200],
                            domain=self._extract_domain(url),
                            source_type=SourceType.RESEARCH,
                            relevance_score=0
                        )
                        results.append(result)
                except Exception as e:
                    continue

            return results[:num_results]
        except Exception as e:
            print(f"百度学术搜索失败: {str(e)}")
            return []

    def search_baidu(self, query: str, num_results: int = 30):
        url = f"https://www.baidu.com/s?wd={urllib.parse.quote(query)}&rn={num_results}"
        headers = self.get_random_headers()
        headers['Referer'] = 'https://www.baidu.com/'

        try:
            response = requests.get(url, headers=headers, timeout=15)
            response.raise_for_status()

            response.encoding = 'utf-8'
            soup = BeautifulSoup(response.text, 'html.parser')

            results = []
            search_items = soup.find_all('div', class_='result')

            for item in search_items:
                try:
                    title_elem = item.find('h3')
                    link_elem = title_elem.find('a') if title_elem else None

                    if link_elem and 'href' in link_elem.attrs:
                        raw_url = link_elem['href']
                        title = link_elem.get_text(strip=True)

                        if 'baidu.com/baidu.php' in raw_url:
                            try:
                                parsed = urllib.parse.urlparse(raw_url)
                                params = urllib.parse.parse_qs(parsed.query)
                                if 'url' in params:
                                    url = params['url'][0]
                                    url = urllib.parse.unquote(url)
                                    url = urllib.parse.unquote(url)
                            except:
                                url = raw_url
                        else:
                            url = raw_url

                        snippet_elem = item.find('div', class_='c-abstract')
                        if not snippet_elem:
                            snippet_elem = item.find('span', class_='c-span-last')
                        snippet = snippet_elem.get_text(strip=True) if snippet_elem else ""

                        result = SearchResult(
                            title=title,
                            url=url,
                            snippet=snippet[:200],
                            domain=self._extract_domain(url),
                            source_type=self._classify_source(url),
                            relevance_score=0
                        )
                        results.append(result)
                except Exception as e:
                    continue

            return results[:num_results]
        except Exception as e:
            print(f"百度搜索失败: {str(e)}")
            return []

    def search_bing(self, query: str, num_results: int = 30):
        url = f"https://cn.bing.com/search?q={urllib.parse.quote(query)}"
        headers = self.get_random_headers()
        headers['Referer'] = 'https://cn.bing.com/'

        try:
            response = requests.get(url, headers=headers, timeout=15)
            response.raise_for_status()

            response.encoding = 'utf-8'
            soup = BeautifulSoup(response.text, 'html.parser')

            results = []
            search_items = soup.find_all('li', class_='b_algo')

            for item in search_items:
                try:
                    title_elem = item.find('h2')
                    link_elem = title_elem.find('a') if title_elem else None

                    if link_elem and 'href' in link_elem.attrs:
                        url = link_elem['href']
                        title = link_elem.get_text(strip=True)

                        snippet_elem = item.find('p')
                        snippet = snippet_elem.get_text(strip=True) if snippet_elem else ""

                        result = SearchResult(
                            title=title,
                            url=url,
                            snippet=snippet[:200],
                            domain=self._extract_domain(url),
                            source_type=self._classify_source(url),
                            relevance_score=0
                        )
                        results.append(result)
                except Exception as e:
                    continue

            return results[:num_results]
        except Exception as e:
            print(f"Bing搜索失败: {str(e)}")
            return []

    def search_360(self, query: str, num_results: int = 30):
        url = f"https://www.so.com/s?q={urllib.parse.quote(query)}"
        headers = self.get_random_headers()
        headers['Referer'] = 'https://www.so.com/'

        try:
            response = requests.get(url, headers=headers, timeout=15)
            response.raise_for_status()

            response.encoding = 'utf-8'
            soup = BeautifulSoup(response.text, 'html.parser')

            results = []
            search_items = soup.find_all('li', class_='res-list')

            for item in search_items:
                try:
                    title_elem = item.find('h3')
                    link_elem = title_elem.find('a') if title_elem else None

                    if link_elem and 'href' in link_elem.attrs:
                        url = link_elem['href']
                        title = link_elem.get_text(strip=True)

                        snippet_elem = item.find('p')
                        snippet = snippet_elem.get_text(strip=True) if snippet_elem else ""

                        result = SearchResult(
                            title=title,
                            url=url,
                            snippet=snippet[:200],
                            domain=self._extract_domain(url),
                            source_type=self._classify_source(url),
                            relevance_score=0
                        )
                        results.append(result)
                except Exception as e:
                    continue

            return results[:num_results]
        except Exception as e:
            print(f"360搜索失败: {str(e)}")
            return []

    def search_sogou(self, query: str, num_results: int = 30):
        url = f"https://www.sogou.com/web?query={urllib.parse.quote(query)}"
        headers = self.get_random_headers()
        headers['Referer'] = 'https://www.sogou.com/'

        try:
            response = requests.get(url, headers=headers, timeout=15)
            response.raise_for_status()
            response.encoding = 'utf-8'
            soup = BeautifulSoup(response.text, 'html.parser')

            results = []
            search_items = soup.find_all('div', class_='vrwrap') or soup.find_all('div', class_='vr5wrap')

            for item in search_items:
                try:
                    title_elem = item.find('h3')
                    link_elem = title_elem.find('a') if title_elem else None

                    if link_elem and 'href' in link_elem.attrs:
                        raw_url = link_elem['href']
                        title = link_elem.get_text(strip=True)
                        url = raw_url if raw_url.startswith('http') else 'https://www.sogou.com' + raw_url

                        snippet_elem = item.find('p', class_='str-info')
                        if not snippet_elem:
                            snippet_elem = item.find('div', class_='str-box')
                        snippet = snippet_elem.get_text(strip=True) if snippet_elem else ""

                        result = SearchResult(
                            title=title,
                            url=url,
                            snippet=snippet[:200],
                            domain=self._extract_domain(url),
                            source_type=self._classify_source(url),
                            relevance_score=0
                        )
                        results.append(result)
                except Exception as e:
                    continue

            return results[:num_results]
        except Exception as e:
            print(f"搜狗搜索失败: {str(e)}")
            return []

    def fetch_content(self, url: str):
        try:
            headers = self.get_random_headers()
            headers['Referer'] = 'https://www.google.com/'

            response = requests.get(url, headers=headers, timeout=20, allow_redirects=True)
            response.raise_for_status()

            if 'text/html' not in response.headers.get('Content-Type', ''):
                return False, "", "非HTML内容"

            response.encoding = 'utf-8'

            soup = BeautifulSoup(response.text, 'html.parser')

            for script in soup(['script', 'style', 'nav', 'footer', 'header', 'aside']):
                script.decompose()

            content_parts = []

            main_containers = soup.find_all(['article', 'main'])
            if not main_containers:
                main_containers = soup.find_all('div', class_=['content', 'article', 'main', 'post', 'text', 'entry', 'post-content', 'article-content', 'body'])

            for container in main_containers:
                for p in container.find_all('p'):
                    text = p.get_text(strip=True)
                    if len(text) > 50:
                        content_parts.append(text)

            if len(content_parts) < 5:
                for p in soup.find_all('p'):
                    text = p.get_text(strip=True)
                    if len(text) > 50 and text not in content_parts:
                        content_parts.append(text)

            if len(content_parts) < 3:
                text_elements = soup.find_all(['div', 'section'])
                for elem in text_elements:
                    text = elem.get_text(strip=True)
                    if len(text) > 100 and len(text) < 5000:
                        sentences = re.split(r'[。！？\n]', text)
                        for sentence in sentences:
                            sentence = sentence.strip()
                            if len(sentence) > 50:
                                content_parts.append(sentence)

            if not content_parts:
                all_text = soup.get_text(separator='\n', strip=True)
                lines = [line.strip() for line in all_text.split('\n') if len(line.strip()) > 50]
                content_parts = lines[:30]

            unique_content = []
            seen = set()
            for part in content_parts:
                normalized = part[:50].lower()
                if normalized not in seen:
                    seen.add(normalized)
                    unique_content.append(part)

            content = '\n\n'.join(unique_content[:40])

            if len(content) < 200:
                return False, "", "内容太短或提取失败"

            content = self._clean_text(content)

            return True, content, None
        except Exception as e:
            return False, "", str(e)

    def _clean_text(self, text: str) -> str:
        text = re.sub(r'[^\u4e00-\u9fa5a-zA-Z0-9。！？，、；：""''（）《》 \\s]', '', text)
        text = re.sub(r'\s+', ' ', text)
        text = text.strip()
        
        lines = text.split('\n')
        cleaned_lines = []
        
        journal_keywords = ['下载', '引用', '参考文献', 'EndNote', 'BibTex', 'RIS', 'RefWorks', 'ProCite', '文献管理', '导出', '格式']
        
        for line in lines:
            chinese_chars = re.findall(r'[\u4e00-\u9fa5]', line)
            if len(chinese_chars) < len(line) * 0.3:
                continue
            if len(line) < 20:
                continue
            if len(chinese_chars) == 0:
                continue
            
            has_journal_noise = any(keyword in line for keyword in journal_keywords)
            if has_journal_noise:
                continue
            
            cleaned_lines.append(line)
        
        text = '\n'.join(cleaned_lines)
        return text

    def _extract_domain(self, url: str):
        try:
            parsed = urllib.parse.urlparse(url)
            return parsed.netloc
        except:
            return ""

    def _classify_source(self, url: str):
        domain = self._extract_domain(url)
        domain_lower = domain.lower()

        if 'baike' in domain_lower or 'kepu' in domain_lower or 'wikipedia' in domain_lower or 'pedia' in domain_lower:
            return SourceType.POPULAR_SCIENCE
        elif 'gov.cn' in domain_lower or 'gov.' in domain_lower:
            return SourceType.GOVERNMENT
        elif 'edu.cn' in domain_lower or 'ac.cn' in domain_lower or 'university' in domain_lower:
            return SourceType.UNIVERSITY
        elif 'cas.cn' in domain_lower or 'research' in domain_lower or 'institute' in domain_lower or 'academy' in domain_lower:
            return SourceType.RESEARCH
        elif 'xueshu' in domain_lower or 'scholar' in domain_lower:
            return SourceType.RESEARCH
        elif 'news.' in domain_lower or domain_lower.endswith('news.cn') or 'xinhua' in domain_lower or 'people' in domain_lower:
            return SourceType.NEWS
        else:
            return SourceType.OTHER
