"""Generate small owned fixtures, never download or commit media."""
import argparse
from pathlib import Path
import subprocess
from chromaframe.dependencies import executable


def generate(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    ffmpeg = executable('ffmpeg')
    common = [ffmpeg, '-hide_banner', '-loglevel', 'error', '-y']
    target = directory / 'colors.mp4'
    subprocess.run(common + ['-f', 'lavfi', '-i', 'color=red:s=160x90:r=10:d=2',
                            '-f', 'lavfi', '-i', 'color=green:s=160x90:r=10:d=2',
                            '-f', 'lavfi', '-i', 'color=blue:s=160x90:r=10:d=2',
                            '-filter_complex', '[0:v][1:v][2:v]concat=n=3:v=1:a=0[v]',
                            '-map', '[v]', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(target)], check=True)
    subprocess.run(common + ['-f', 'lavfi', '-i', 'color=white:s=160x90:r=10:d=0.1',
                            '-c:v', 'libx264', str(directory / 'short.mp4')], check=True)
    subprocess.run(common + ['-i', str(target), '-vf', "select='not(mod(n,3))+eq(n,1)'",
                            '-fps_mode', 'vfr', '-c:v', 'libx264', str(directory / 'vfr.mp4')], check=True)
    subprocess.run(common + ['-i', str(target), '-c', 'copy', '-output_ts_offset', '5',
                            str(directory / 'offset.mp4')], check=True)
    return target


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    generate(parser.parse_args().directory)