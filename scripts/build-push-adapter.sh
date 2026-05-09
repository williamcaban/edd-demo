#!/usr/bin/env bash
# Build and push the hr-rag-adapter image (multi-arch: linux/amd64 + linux/arm64).
# Run this ONCE before the workshop from the edd-demo/ root directory.
#
# Usage:
#   NAMESPACE=yourname ./scripts/build-push-adapter.sh
#   REGISTRY=quay.io NAMESPACE=yourname TAG=v1.0 ./scripts/build-push-adapter.sh

set -euo pipefail

REGISTRY="${REGISTRY:-quay.io}"
NAMESPACE="${NAMESPACE:-wcabanba}"
IMAGE="${IMAGE:-hr-rag-adapter}"
TAG="${TAG:-latest}"
FULL_IMAGE="$REGISTRY/$NAMESPACE/$IMAGE:$TAG"

echo "Building multi-arch adapter image: $FULL_IMAGE"
echo "Platforms: linux/amd64, linux/arm64"
echo ""

# Ensure we are in edd-demo root
if [[ ! -f Containerfile.adapter ]]; then
    echo "Error: run this script from the edd-demo/ directory"
    exit 1
fi

# Stop and remove any containers using this image so the tag can be freed
echo "Stopping any containers using $FULL_IMAGE ..."
podman ps -a --filter "ancestor=$FULL_IMAGE" --format "{{.ID}}" | xargs -r podman rm -f 2>/dev/null || true

# Remove existing local manifest or image with the same tag
podman manifest rm "$FULL_IMAGE" 2>/dev/null || true
podman rmi --force "$FULL_IMAGE" 2>/dev/null || true

# Create a fresh manifest list
podman manifest create "$FULL_IMAGE"

# Build each architecture and add to the manifest
echo "Building linux/amd64..."
podman build \
    --platform linux/amd64 \
    --manifest "$FULL_IMAGE" \
    --file Containerfile.adapter \
    .

echo "Building linux/arm64..."
podman build \
    --platform linux/arm64 \
    --manifest "$FULL_IMAGE" \
    --file Containerfile.adapter \
    .

# Push the multi-arch manifest to the registry
echo ""
echo "Pushing manifest to $FULL_IMAGE ..."
podman manifest push --all "$FULL_IMAGE" "$FULL_IMAGE"

echo ""
echo "Done. Attendees pull with:"
echo "  podman pull $FULL_IMAGE"
echo ""
echo "Update pod.yaml image reference if you used a custom NAMESPACE:"
echo "  sed -i 's|quay.io/wcabanba/hr-rag-adapter:latest|$FULL_IMAGE|g' pod.yaml"
