import copy
import json
import re
import subprocess


class InputError(ValueError):
    """A rejected user input whose message is safe to show; the connector turns only this into a business error."""


# Export presets reuse the two canvases verified with the H3 sampler.
RENDER_SIZE = {
    "672x448": "672x448", "736x416": "736x416",
    "1440x960": "672x448", "1280x720": "736x416", "1920x1080": "736x416",
}


def build_graph(template, job):
    if not isinstance(job['size'], str) or job['size'] not in RENDER_SIZE:
        raise InputError('不支持的画布')
    if type(job['seed']) is not int or not 0 <= job['seed'] <= 2**32-1:
        raise InputError('种子须为 0 到 4294967295 的整数')
    prompt = job['prompt']
    if not isinstance(prompt, str) or not 1 <= len(prompt.strip()) <= 3000:
        raise InputError('提示词须为 1 到 3000 字')
    if type(job['ending']) is not bool or not re.fullmatch('[a-f0-9]{32}', job['id']):
        raise InputError('任务格式不正确')
    graph = copy.deepcopy(template)
    nodes = {n['type']: n for n in graph['nodes']}
    nodes['LoadImage']['widgets_values'][0] = 'first.png'
    width, height = map(int, RENDER_SIZE[job['size']].split('x'))
    shot = nodes['MiniMaxH3ImageToVideo']
    shot['widgets_values'][:4] = [prompt.strip(), width, height, 107]
    nodes['RandomNoise']['widgets_values'][:2] = [job['seed'], 'fixed']
    nodes['BasicScheduler']['widgets_values'][1] = 20
    nodes['CreateVideo']['widgets_values'][0] = 24
    nodes['SaveVideo']['widgets_values'][0] = 'video/' + job['id']
    if job['ending']:
        last = copy.deepcopy(nodes['LoadImage'])
        last['id'] = graph['last_node_id'] = graph['last_node_id'] + 1
        link = graph['last_link_id'] = graph['last_link_id'] + 1
        last['title'], last['widgets_values'][0] = 'Ending frame', 'last.png'
        last['pos'] = [0, 650]
        last['outputs'][0]['links'] = [link]
        slot = next(i for i, v in enumerate(shot['inputs']) if v['name'] == 'last_frame')
        shot['inputs'][slot]['link'] = link
        graph['links'].append([link, last['id'], 0, shot['id'], slot, 'IMAGE'])
        graph['nodes'].append(last)
    return graph

def export_shot(folder, size):
    """Return the final clip and poster; preserve native originals in the render folder."""
    stem = '01-shot'
    files = [folder / (stem + ext) for ext in ('.mp4', '.png')]
    if RENDER_SIZE[size] == size:
        return files
    width, height = size.split('x')
    # Cover and center-crop the slight aspect difference without stretching.
    vf = (f'scale={width}:{height}:force_original_aspect_ratio=increase:flags=lanczos,'
          f'crop={width}:{height},setsar=1')
    results = []
    for src in files:
        dest = src.with_name(f'{stem}-{size}{src.suffix}')
        codec = ['-c:v','libx264','-crf','18','-pix_fmt','yuv420p','-c:a','copy','-movflags','+faststart'] if src.suffix=='.mp4' else ['-frames:v','1']
        subprocess.run(['ffmpeg','-v','error','-nostdin','-y','-i',str(src),
                        '-vf',vf,*codec,str(dest)],check=True)
        results.append(dest)
    return results
