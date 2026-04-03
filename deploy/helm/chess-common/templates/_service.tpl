{{/*
Reusable Service template for Chess Engine Arena microservices.
Port named per Istio convention (http-api) for protocol detection.
*/}}
{{- define "chess-common.service" -}}
apiVersion: v1
kind: Service
metadata:
  name: {{ include "chess-common.fullname" . }}
  labels:
    {{- include "chess-common.labels" . | nindent 4 }}
spec:
  type: {{ .Values.service.type }}
  ports:
    - port: {{ .Values.service.port }}
      targetPort: {{ .Values.service.portName }}
      protocol: TCP
      name: {{ .Values.service.portName }}
  selector:
    {{- include "chess-common.selectorLabels" . | nindent 4 }}
{{- end }}
