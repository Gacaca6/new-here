#!/usr/bin/env bash
# Copy this folder to your new-here Sprite: ./copy.sh ORG
tar cz --exclude=.git --exclude=__pycache__ . | ssh "new-here--default--${1:?Which organisation?}@sprites.dev" 'mkdir -p ~/new-here && tar xz -C ~/new-here'
