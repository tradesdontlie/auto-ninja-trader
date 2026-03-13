import os
import re
from pathlib import Path
from typing import Dict, Any, List, Optional


class StrategyGenerator:
    """Generates and modifies NinjaTrader C# strategy files."""

    def __init__(self, template_path: str, output_dir: str):
        self.template_path = Path(template_path)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)

    def generate_from_template(self, idea_name: str, modifications: Dict[str, Any]) -> str:
        """
        Generate a new strategy from template with modifications.

        Args:
            idea_name: Name for the strategy (used in filename and class name)
            modifications: Dict with optional keys:
                - "description": strategy description string
                - "parameters": dict of param_name -> default_value

        Returns:
            Path to generated strategy file
        """
        with open(self.template_path, 'r') as f:
            template = f.read()

        class_name = self._sanitize_class_name(idea_name)

        # Replace class name in declaration
        template = re.sub(
            r'public class \w+ : Strategy',
            f'public class {class_name} : Strategy',
            template
        )

        # Replace Name property
        template = re.sub(
            r'Name = "[^"]*"',
            f'Name = "{class_name}"',
            template
        )

        # Apply description if provided
        if "description" in modifications:
            template = re.sub(
                r'Description = "[^"]*"',
                f'Description = "{modifications["description"]}"',
                template
            )

        # Update parameter defaults if provided
        for param_name, param_value in modifications.get("parameters", {}).items():
            template = self._update_parameter(template, param_name, param_value)

        output_file = self.output_dir / f"{class_name}.cs"
        with open(output_file, 'w') as f:
            f.write(template)

        return str(output_file)

    def _sanitize_class_name(self, name: str) -> str:
        """Convert idea name to valid C# class name."""
        # Remove non-alphanumeric except spaces
        name = re.sub(r'[^a-zA-Z0-9\s]', '', name)
        # PascalCase: capitalize each word, join with underscore removed
        parts = name.split()
        return ''.join(word.capitalize() for word in parts)

    def _update_parameter(self, template: str, param_name: str, param_value: Any) -> str:
        """Update a parameter default value in the template."""
        # Match: public TYPE ParamName { get; set; } = VALUE;
        pattern = rf'(\b{param_name}\s*\{{\s*get\s*;\s*set\s*\}}\s*=\s*)[^;]+;'
        replacement = rf'\g<1>{param_value};'
        return re.sub(pattern, replacement, template)

    def modify_strategy(self, strategy_file: str, modifications: Dict[str, Any]) -> None:
        """
        Modify an existing strategy file in place.

        Args:
            strategy_file: Path to existing .cs file
            modifications: Dict with optional keys:
                - "parameters": dict of param_name -> default_value
                - "description": new description string
        """
        with open(strategy_file, 'r') as f:
            content = f.read()

        if "description" in modifications:
            content = re.sub(
                r'Description = "[^"]*"',
                f'Description = "{modifications["description"]}"',
                content
            )

        if "parameters" in modifications:
            for param_name, param_value in modifications["parameters"].items():
                content = self._update_parameter(content, param_name, param_value)

        with open(strategy_file, 'w') as f:
            f.write(content)
