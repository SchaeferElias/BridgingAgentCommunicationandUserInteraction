# Code Snippets for the thesis "Bridging Agent Communication and User Interaction in Enterprise Multi-Agent Systems"

This repository provides the code accompanying the bachelor thesis *Bridging
Agent Communication and User Interaction in Enterprise Multi-Agent Systems*.

The snippets are intended to give an overview of how the practices explained
theoretically in the thesis can be implemented.
They are meant to illustrate the central arguments of the thesis and are not
optimized for real-world use.

To showcase the respective example, most folders additionally include either a
Jupyter notebook, an image, or a video.

## 0_01_a2uiViewer & 0_02_openuiViewer

Two helper applications that render an A2UI surface or an OpenUI surface with one
example styling.
Both viewers are fully AI-generated, as they serve only to present content and
do not demonstrate an implementation discussed in the thesis.

## 1_01_surfaceMerging

Shows how surfaces expressed in A2UI and OpenUI can be merged when they are
generated independently by multiple sub-agents.

## 2_01_hitlSchemaDefinitions

Contains the core HITL JSON Schema definitions developed in the thesis.

## 2_02_hitlExamples

Provides valid examples of a HITL request and a HITL response conforming to the
schema definitions.

## 3_01_LangGraphHitlIntegration & 3_02_CrewAIHitlIntegration

These examples show how the framework-specific interruption logic of LangGraph
and CrewAI is translated into the unified HITL protocol.
For LangGraph, the translation happens at the API layer, by translating the
interrupt payload returned by the running graph.
For CrewAI, it happens inside the run through a tool-call hook, driven from the
CLI.
The point at which the framework-specific representation is translated into the
HITL protocol depends on the use case.
These examples serve to demonstrate the translation in general.

## 4_01_A2AExtensionExample

An example of an A2A agent that implements the HITL protocol as an A2A extension.
The agent runs deterministically, focusing on integrating the extension within
the SDK instead of the internal logic of an agent.

## 5_01_hitl_a2ui_converter & 5_02_hitl_openui_converter

These two folders provide scripts that translate back and forth between the HITL
protocol and either A2UI or OpenUI in a statically defined way.
The A2UI translation targets the basic component catalog, and the OpenUI
translation targets the OpenUI standard library.
