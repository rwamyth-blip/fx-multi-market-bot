FROM python:3.12-slim
WORKDIR /app
COPY . .
RUN pip install -e .
CMD ["fx-candlestick","scan","data/samples/EURUSD_sample.csv"]
