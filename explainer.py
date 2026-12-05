"""Queue a local motion-use project as an explainer job: python3 explainer.py PROJECT [--title T] [--submit]

The job appears in the Personal workspace. Render it from the studio's "Connect explainer Colab" cell.
"""
import argparse
import agent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('project')
    ap.add_argument('--title', default='')
    ap.add_argument('--submit', action='store_true', help='upload to the Drive queue right away')
    a = ap.parse_args()
    meta = agent.create_explainer('github', a.project, a.title)
    if a.submit:
        meta = agent.submit(agent.local_root('github')/meta['id'], meta)
    print(meta['id'], meta['state'], meta['prompt'], meta['size'])


if __name__ == '__main__':
    main()
