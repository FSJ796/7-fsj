"""车牌识别封装：hyperlpr3（ONNX，CPU 推理），权重本地化，不做模型训练。

对外只暴露 recognize()，返回统一结构：
    {
        'success': bool,
        'plate': str,
        'confidence': float,
        'box': [x, y, w, h] or None,
        'elapsed_ms': int,
        'error': str
    }
"""
import logging
import os
import time

from django.conf import settings

logger = logging.getLogger('core')

_engine = None
_engine_error = None
_engine_ready = False


def _prepare_model_folder():
    """把 hyperlpr3 的模型目录指到项目内 models/.hyperlpr3，保证离线可用。"""
    model_dir = settings.PARKING.get('PLATE_MODEL_DIR')
    if not model_dir:
        return
    os.makedirs(model_dir, exist_ok=True)
    hyperlpr_home = os.path.join(model_dir, '.hyperlpr3')
    os.makedirs(hyperlpr_home, exist_ok=True)
    # hyperlpr3 在 import 时通过 HOMEPATH/HOME 计算默认模型目录
    os.environ['HOMEPATH'] = model_dir
    os.environ['HOME'] = model_dir


def get_engine():
    """惰性加载识别引擎，加载失败不影响系统其它功能。"""
    global _engine, _engine_error, _engine_ready
    if _engine_ready:
        return _engine
    _engine_ready = True
    try:
        _prepare_model_folder()
        import hyperlpr3 as lpr3

        folder = os.path.join(settings.PARKING['PLATE_MODEL_DIR'], '.hyperlpr3')
        _engine = lpr3.LicensePlateCatcher(detect_level=lpr3.DETECT_LEVEL_LOW, folder=folder)
        logger.info('车牌识别引擎加载成功，模型目录：%s', folder)
    except Exception as exc:  # noqa: BLE001 识别引擎不可用时降级为人工录入
        _engine = None
        _engine_error = str(exc)
        logger.warning('车牌识别引擎加载失败：%s', exc)
    return _engine


def is_available():
    return get_engine() is not None


def _failure(start_time, error):
    return {
        'success': False,
        'plate': '',
        'confidence': 0.0,
        'box': None,
        'elapsed_ms': int((time.time() - start_time) * 1000),
        'error': error,
    }


def recognize(image_path):
    """识别图片中的车牌。"""
    started = time.time()
    engine = get_engine()
    if engine is None:
        return _failure(started, '车牌识别引擎不可用：%s' % (_engine_error or '未安装 hyperlpr3'))

    try:
        import cv2

        image = cv2.imread(str(image_path))
        if image is None:
            return _failure(started, '无法读取图片文件')
        results = engine(image)
    except Exception as exc:  # noqa: BLE001
        logger.exception('车牌识别异常')
        return _failure(started, '识别失败：%s' % exc)

    if not results:
        return _failure(started, '未识别到车牌，请调整角度或人工录入')

    best = max(results, key=lambda item: float(item[1]))
    plate = str(best[0]).replace('·', '').replace(' ', '').upper()
    confidence = round(float(best[1]), 4)
    box = None
    if len(best) > 3 and best[3] is not None:
        box = [int(round(float(value))) for value in best[3][:4]]

    return {
        'success': True,
        'plate': plate,
        'confidence': confidence,
        'box': box,
        'elapsed_ms': int((time.time() - started) * 1000),
        'error': '',
    }
