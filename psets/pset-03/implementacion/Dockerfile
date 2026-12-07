FROM python:3.12-slim
WORKDIR /app
COPY dominio ./dominio
COPY casos_de_uso ./casos_de_uso
COPY adaptadores ./adaptadores
COPY simulacion.py .
CMD ["python", "-B", "-u", "simulacion.py"]
