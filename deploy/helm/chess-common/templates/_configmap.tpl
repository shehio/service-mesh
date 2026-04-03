{{/*
Reusable ConfigMap template for Chess Engine Arena microservices.
Produces a ConfigMap from .Values.config map entries.
*/}}
{{- define "chess-common.configmap" -}}
{{- if .Values.config }}
apiVersion: v1
kind: ConfigMap
metadata:
  name: {{ include "chess-common.fullname" . }}
  labels:
    {{- include "chess-common.labels" . | nindent 4 }}
data:
  {{- range $key, $value := .Values.config }}
  {{ $key }}: {{ $value | quote }}
  {{- end }}
{{- end }}
{{- end }}
