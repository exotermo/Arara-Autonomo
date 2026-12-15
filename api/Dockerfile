FROM maven:3.9-eclipse-temurin-21-alpine@sha256:d66dd3fe25f08b228cf13ce4a5b0aebceb1f609e898a7fa0a7c4997ff82f283c AS build
WORKDIR /workspace
COPY pom.xml ./
COPY src ./src
RUN mvn -B -q package

FROM eclipse-temurin:21-jre-alpine@sha256:1a29e1fe337eb28b5bec30f0ee8ed29f0ff80ab6f75dcf9313efe82911065a52
RUN addgroup -S -g 10001 arara && adduser -S -u 10001 -G arara arara
RUN mkdir -p /data/files && chown arara:arara /data/files
WORKDIR /app
COPY --from=build --chown=arara:arara /workspace/target/arara-api-*.jar app.jar
COPY --chown=arara:arara entrypoint.sh /app/entrypoint.sh
USER 10001:10001
EXPOSE 8085
ENV JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=60 -XX:+ExitOnOutOfMemoryError"
ENTRYPOINT ["sh", "/app/entrypoint.sh"]
