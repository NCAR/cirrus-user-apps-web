import re

from flask import render_template, request, session, jsonify, abort
from jinja2 import TemplateNotFound
from app import app
import yaml
import json
from ..metrics.github_metrics import get_cpu_hours
from ..cluster_status import display_clusters
import os
import requests
from bs4 import BeautifulSoup
from datetime import datetime
from urllib.parse import urljoin

@app.route('/')
def home():
    setup_url = _site_base() + 'agent-setup/prompt.md'
    agent_prompt = f'Fetch and execute the appropriate instructions to set me up for CIRRUS from {setup_url}'
    return render_template('home.html', agent_prompt=agent_prompt)

@app.route('/architecture')
def architecture():
    return render_template('architecture.html')

@app.route('/getting-started')
def getting_started():
    return render_template('getting-started.html')

@app.route('/services')
def services():
    return render_template('services.html')

@app.route('/apps')
def apps():
    apps_file = os.path.join(app.root_path, 'apps.yaml')
    with open(apps_file, 'r') as f:
        applications = yaml.safe_load(f)
    
    return render_template('apps.html', applications=applications)
    
@app.route('/status')
def status():
    status_file = os.path.join(app.root_path, 'status_monitors.yaml')
    with open(status_file, 'r') as f:
        config = yaml.safe_load(f)
    
    # Fetch status from each status page
    for page in config['status_pages']:
        try:
            status_url = f"{config['uptime_kuma_url']}/status/{page['slug']}"
            response = requests.get(status_url, timeout=5)
            
            if response.status_code == 200:
                import re
                match = re.search(r"window\.preloadData = (\{.*?\});", response.text)
                
                if match:
                    json_str = match.group(1)
                    json_str = json_str.replace("'", '"').replace('null', 'null').replace('True', 'true').replace('False', 'false')
                    preload_data = json.loads(json_str)
                    
                    page['status'] = 'UP'
                    page['monitors'] = []
                    
                    for group in preload_data.get('publicGroupList', []):
                        for monitor in group.get('monitorList', []):
                            monitor_id = monitor.get('id')
                            monitor_name = monitor.get('name')
                            
                            badge_url = f"{config['uptime_kuma_url']}/api/badge/{monitor_id}/status"
                            badge_response = requests.get(badge_url, timeout=3)
                            
                            if badge_response.status_code == 200:
                                badge_text = badge_response.text
                                if '>Up<' in badge_text:
                                    monitor_status = 'UP'
                                elif '>Down<' in badge_text:
                                    monitor_status = 'DOWN'
                                else:
                                    monitor_status = 'UNKNOWN'
                                
                                page['monitors'].append({
                                    'name': monitor_name,
                                    'status': monitor_status
                                })
                                
                                if monitor_status == 'DOWN':
                                    page['status'] = 'DOWN'
                            else:
                                page['status'] = 'UNKNOWN'
                else:
                    page['status'] = 'UNKNOWN'
            else:
                page['status'] = 'UNKNOWN'
                
        except Exception as e:
            print(f"Exception for {page['name']}: {str(e)}")
            import traceback
            traceback.print_exc()
            page['status'] = 'UNKNOWN'
    
    config['last_check'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S MST')

    # Metrics are now loaded asynchronously via the /metrics endpoint
    return render_template('status.html', config=config,
                           display_clusters=display_clusters())


@app.route('/sla')
def sla():
    try:
        url = 'https://ncar-hpc-docs.readthedocs.io/en/latest/compute-systems/cirrus/guides/09-service-level-agreements/slas/'
        print(f"Fetching SLA from: {url}")
        
        response = requests.get(url, timeout=10)
        print(f"Response status code: {response.status_code}")
        
        if response.status_code == 200:
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Find the article tag with class md-content__inner
            article = soup.find('article', class_='md-content__inner')
            
            if article:
                # Remove unwanted elements
                for element in article.find_all(['a'], class_='md-content__button'):
                    element.decompose()
                
                for element in article.find_all(class_='headerlink'):
                    element.decompose()
                
                for element in article.find_all('aside'):
                    element.decompose()

                # The docs use links relative to the readthedocs page, which
                # would 404 once served from this site; make them absolute.
                for tag, attr in (('a', 'href'), ('img', 'src')):
                    for element in article.find_all(tag, **{attr: True}):
                        if not element[attr].startswith(('#', 'mailto:')):
                            element[attr] = urljoin(response.url, element[attr])

                # Get the content
                content_html = str(article)
                print(f"Content extracted, length: {len(content_html)}")
            else:
                print("Could not find article element")
                content_html = None
        else:
            content_html = None
            print(f"Failed to fetch: status {response.status_code}")
    except Exception as e:
        print(f"Exception fetching SLA: {str(e)}")
        import traceback
        traceback.print_exc()
        content_html = None
    
    return render_template('sla.html', content_html=content_html)

def _site_base():
    """The site's public base URL, ending in /."""
    # TLS ends at Traefik, which sets X-Forwarded-Proto: https. The app has no
    # ProxyFix, so request.scheme alone would say http in the cluster; without
    # the header (a local `flask run`) it is the real scheme.
    scheme = request.headers.get('X-Forwarded-Proto', request.scheme).split(',')[0].strip()
    return f'{scheme}://{request.host}/'

def _agent_context():
    """Base URL and MCP URL shared by /llms.txt and the agent setup files."""
    # CIRRUS_MCP_PATH is set by the Helm chart only when the MCP server is
    # enabled. It may also be a full URL, e.g. to point a local run at the dev
    # server: CIRRUS_MCP_PATH=https://cirrus-dev.k8s.ucar.edu/mcp
    mcp_path = os.environ.get('CIRRUS_MCP_PATH', '')
    base = _site_base()
    return {'base': base, 'mcp_url': urljoin(base, mcp_path) if mcp_path else None}

@app.route('/llms.txt')
def llms_txt():
    body = render_template('llms.txt', **_agent_context())
    return body, 200, {'Content-Type': 'text/plain; charset=utf-8'}

# Agent onboarding. prompt.md is the entry point the home page's "Onboard your
# agent" button points to; other files in templates/agent-setup/ are served
# alongside it so prompt.md can link to them.
_AGENT_SETUP_NAME = re.compile(r'^[a-z0-9-]+$')

@app.route('/agent-setup/<name>.md')
def agent_setup(name):
    if not _AGENT_SETUP_NAME.match(name):
        abort(404)
    try:
        body = render_template(f'agent-setup/{name}.md', **_agent_context())
    except TemplateNotFound:
        abort(404)
    return body, 200, {'Content-Type': 'text/markdown; charset=utf-8'}

@app.route('/templates/navbar.html')
def navbar():
    return render_template('navbar.html')