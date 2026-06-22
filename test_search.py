import requests
from bs4 import BeautifulSoup
from urllib.parse import quote

url = f'https://www.baidu.com/s?wd={quote("热泵")}&rn=10'
headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}

try:
    response = requests.get(url, headers=headers, timeout=10)
    print(f'Status: {response.status_code}')
    print(f'Encoding: {response.encoding}')
    print(f'Content length: {len(response.content)}')
    print('---')
    
    response.encoding = 'utf-8'
    soup = BeautifulSoup(response.text, 'html.parser')
    print('Title:', soup.title.string if soup.title else 'No title')
    
    results = soup.select('h3.t a')
    print(f'Found {len(results)} results with h3.t a')
    
    results2 = soup.find_all('a', href=True)
    print(f'Found {len(results2)} links total')
    
    if results:
        for i, item in enumerate(results[:3]):
            print(f'{i+1}. {item.get_text(strip=True)}')
            print(f'   URL: {item.get("href", "")}')
            
except Exception as e:
    print(f'Error: {e}')
