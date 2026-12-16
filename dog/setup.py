from setuptools import find_packages, setup

package_name = 'dog'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/launch', ['launch/build_map.launch.py', 'launch/patrol.launch.py', 'launch/cam.launch.py',
                                              'launch/mission.launch.py']),
        ('share/' + package_name + '/config', ['config/build_map.yaml']),
        ('share/' + package_name + '/models', ['models/yolov8_pc.onnx']),
        ('share/' + package_name + '/pictures', ['pictures/mouse.jpg', 'pictures/remote.jpg', 'pictures/bottle.jpg',
                                                'pictures/start.jpg']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='vboxuser',
    maintainer_email='vboxuser@todo.todo',
    description='TODO: Package description',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'dog_node = dog.dog_node:main',
            'build_map = dog.build_map_node:main',
            'dance = dog.dance_node:main',
            'patrol = dog.patrol_node:main',
            'detect = dog.detect_node:main',
            'positions = dog.positions_node:main',
        ],
    },
)
