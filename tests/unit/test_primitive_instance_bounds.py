import numpy as np
import pytest
import trimesh

from pyrender import Mesh, Primitive, Scene


def _instance_pose(kind):
    pose = np.eye(4)
    if kind == 'rotation':
        pose[:3, :3] = [[0., -1., 0.], [1., 0., 0.], [0., 0., 1.]]
    elif kind == 'tilt':
        pose = trimesh.transformations.rotation_matrix(.7, [1., 2., 3.])
    elif kind == 'scale':
        pose[:3, :3] = np.diag([2., .5, 3.])
    elif kind == 'reflection':
        pose[:3, :3] = np.diag([-1., 2., .5])
    elif kind == 'shear':
        pose[:3, :3] = [[1., .5, 0.], [0., 1., .25], [0., 0., 1.]]
    if kind != 'identity':
        pose[:3, 3] = [7., -3., 5.]
    return pose


@pytest.mark.parametrize('kind', [
    'identity', 'translation', 'rotation', 'tilt', 'scale', 'reflection',
    'shear'])
@pytest.mark.parametrize('multiple', [False, True])
@pytest.mark.parametrize('point_cloud', [False, True])
def test_instance_bounds_include_full_transform(kind, multiple, point_cloud):
    box = trimesh.creation.box(extents=[2., 4., 6.])
    box.apply_translation([3., -2., 1.])
    poses = _instance_pose(kind)
    if multiple:
        second = np.eye(4)
        second[:3, 3] = [-10., 7., 2.]
        poses = np.stack([poses, second])
    if point_cloud:
        mesh = Mesh.from_points(box.vertices, poses=poses)
    else:
        mesh = Mesh.from_trimesh(box, poses=poses)
    primitive = mesh.primitives[0]
    original_positions = primitive.positions.copy()
    original_poses = primitive.poses.copy()
    vertices = np.vstack([
        trimesh.transform_points(box.vertices, pose)
        for pose in primitive.poses])
    expected = np.array([vertices.min(axis=0), vertices.max(axis=0)])
    scene = Scene()
    scene.add(mesh)

    for bounded in (primitive, mesh, scene):
        np.testing.assert_allclose(bounded.bounds, expected, atol=2e-6)
        np.testing.assert_allclose(
            bounded.centroid, expected.mean(axis=0), atol=2e-6)
        np.testing.assert_allclose(
            bounded.extents, expected[1] - expected[0], atol=2e-6)
        np.testing.assert_allclose(
            bounded.scale, np.linalg.norm(expected[1] - expected[0]))
    np.testing.assert_array_equal(primitive.positions, original_positions)
    np.testing.assert_array_equal(primitive.poses, original_poses)


def test_replacing_instance_poses_invalidates_transformed_bounds():
    box = trimesh.creation.box(extents=[2., 4., 6.])
    box.apply_translation([3., -2., 1.])
    primitive = Primitive(box.vertices)
    np.testing.assert_array_equal(primitive.bounds, box.bounds)
    for kind in ('rotation', 'scale', 'reflection'):
        primitive.poses = _instance_pose(kind)
        vertices = trimesh.transform_points(box.vertices, primitive.poses[0])
        expected = np.array([vertices.min(axis=0), vertices.max(axis=0)])
        np.testing.assert_allclose(primitive.bounds, expected)
    primitive.poses = None
    np.testing.assert_array_equal(primitive.bounds, box.bounds)


def test_instance_bounds_enclose_non_box_vertices():
    sphere = trimesh.creation.icosphere(subdivisions=1)
    sphere.apply_translation([1., 2., 3.])
    primitive = Primitive(sphere.vertices, poses=_instance_pose('tilt'))
    vertices = trimesh.transform_points(
        primitive.positions, primitive.poses[0])
    assert np.all(vertices >= primitive.bounds[0] - 2e-6)
    assert np.all(vertices <= primitive.bounds[1] + 2e-6)
