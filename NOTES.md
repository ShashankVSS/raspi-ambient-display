# Dashboard Motion Detector Notes

Install OpenCV in the project virtualenv:

```bash
source venv/bin/activate
pip install opencv-python
```

Check that the webcam is visible:

```bash
ls /dev/video*
```

Run the motion detector manually from the project root:

```bash
venv/bin/python motion_detector.py
```

It writes motion state to `config/motion.json`. The web display polls `/motion`.

Install and enable the systemd service:

```bash
sudo cp dashboard-motion.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable dashboard-motion.service
sudo systemctl start dashboard-motion.service
sudo systemctl status dashboard-motion.service
```

## Weather Service

The weather service fetches current conditions from Open-Meteo for Hamilton,
Ontario and writes `config/weather.json`. Open-Meteo does not need an API key.

Run it manually from the project root:

```bash
venv/bin/python weather_service.py
```

Install and enable the systemd service:

```bash
sudo cp dashboard-weather.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable dashboard-weather.service
sudo systemctl start dashboard-weather.service
sudo systemctl status dashboard-weather.service
```
